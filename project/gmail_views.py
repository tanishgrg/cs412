# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Optional Gmail account connection, callback, sync, and disconnect views.

import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare
from django.views import View
from .views import StudentRequiredMixin
from . import gmail


class GmailSettingsView(StudentRequiredMixin, View):
    """Explain the optional integration even when no credentials are configured."""

    def get(self, request):
        """Show configuration and connection state without exposing credentials."""
        configured = gmail.configured()
        return render(request, 'project/gmail.html', {'configured':configured, 'connected':bool(gmail.read_token(request.session)) if configured else False})


class GmailConnectView(StudentRequiredMixin, View):
    """Start Google consent with session-bound state and PKCE."""

    def post(self, request):
        """Redirect request to Google only after an explicit CSRF-protected action."""
        if not gmail.configured():
            messages.info(request, 'Gmail is not configured on this server yet.')
            return redirect('project:gmail')
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        request.session['gmail_oauth'] = {'state':state, 'verifier':verifier, 'created':time.time(), 'user_id':request.user.pk}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        params = dict(client_id=settings.GMAIL_CLIENT_ID,redirect_uri=settings.GMAIL_REDIRECT_URI,response_type='code',scope=gmail.SCOPE,state=state,code_challenge=challenge,code_challenge_method='S256',access_type='offline',prompt='consent')
        return redirect('https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(params))


class GmailCallbackView(StudentRequiredMixin, View):
    """Exchange a one-time Google authorization code and encrypt the token."""

    def get(self, request):
        """Validate request state, its age, and its user before exchanging credentials."""
        flow = request.session.pop('gmail_oauth', {})
        if not gmail.configured() or not flow or not constant_time_compare(flow.get('state',''),request.GET.get('state','')) or flow.get('user_id') != request.user.pk or time.time()-flow.get('created',0)>600:
            messages.error(request, 'Gmail connection expired or could not be verified. Please connect again.')
            return redirect('project:gmail')
        if request.GET.get('error') or not request.GET.get('code'):
            messages.info(request, 'Gmail authorization was not completed.')
            return redirect('project:gmail')
        try:
            token = gmail.request_json(gmail.TOKEN_URL, data=dict(code=request.GET['code'],client_id=settings.GMAIL_CLIENT_ID,client_secret=settings.GMAIL_CLIENT_SECRET,redirect_uri=settings.GMAIL_REDIRECT_URI,grant_type='authorization_code',code_verifier=flow['verifier']))
            if 'access_token' not in token or gmail.SCOPE not in token.get('scope','').split():
                raise ValueError('Missing read permission')
            token['expires_at'] = time.time()+int(token.get('expires_in',3600))
            gmail.save_token(request.session,token)
            messages.success(request, 'Gmail connected. Sync when you want to check recruiting updates.')
        except (URLError, ValueError, KeyError, TimeoutError):
            messages.error(request, 'Google could not complete the connection. Check configuration and reconnect.')
        return redirect('project:gmail')


class GmailSyncView(StudentRequiredMixin, View):
    """Run a bounded manual sync without making Gmail necessary for the tracker."""

    def post(self, request):
        """Process request user's recent recruiting messages and report aggregate results."""
        if not gmail.configured():
            messages.info(request, 'Gmail is not configured on this server yet.')
            return redirect('project:gmail')
        try:
            token = gmail.access_token(request.session)
            result = gmail.sync_messages(request.user.student,token)
            messages.success(request, f"Gmail sync: {result['updated']} updated, {result['skipped']} skipped, {result['already_processed']} already processed.")
            if result['more_available']:
                messages.info(request, 'Only the latest 50 matching messages were checked. Older results were not scanned.')
        except (URLError, ValueError, KeyError, TimeoutError):
            messages.error(request, 'Gmail sync could not finish. Your tracker is available; try reconnecting Gmail.')
        return redirect('project:gmail')


class GmailDisconnectView(StudentRequiredMixin, View):
    """Revoke Google authorization when possible and always erase local credentials."""

    def post(self, request):
        """Remove request session tokens and attempt revocation without logging private data."""
        token = gmail.read_token(request.session) if gmail.configured() else None
        revoked = False
        try:
            if token:
                data = urlencode({'token':token.get('refresh_token') or token['access_token']}).encode()
                with urlopen(Request('https://oauth2.googleapis.com/revoke',data=data,headers={'Content-Type':'application/x-www-form-urlencoded'}),timeout=15):
                    revoked = True
        except (URLError, ValueError, KeyError, TimeoutError):
            pass
        request.session.pop('gmail_token',None)
        request.session.pop('gmail_oauth',None)
        messages.success(request, 'Local Gmail credentials removed.')
        if token and not revoked:
            messages.info(request, 'Google revocation was unavailable. Remove InternTrack access in your Google account permissions.')
        return redirect('project:gmail')
