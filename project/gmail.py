# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Optional encrypted Gmail OAuth support and conservative recruiting matching.

import hashlib
import json
import re
import time
from datetime import datetime, timezone as datetime_timezone
from email.utils import parseaddr
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from django.conf import settings
from django.db import transaction
from .models import Application, ProcessedGmailMessage

SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
API_URL = 'https://gmail.googleapis.com/gmail/v1/users/me/'


def configured():
    """Return whether all required server-side OAuth configuration is available."""
    if not all([settings.GMAIL_CLIENT_ID, settings.GMAIL_CLIENT_SECRET, settings.GMAIL_REDIRECT_URI, settings.GMAIL_TOKEN_KEY]):
        return False
    try:
        cipher()
    except (ImportError, ValueError):
        return False
    return True


def cipher():
    """Build the token encryption cipher from the separate environment key."""
    from cryptography.fernet import Fernet
    return Fernet(settings.GMAIL_TOKEN_KEY.encode())


def request_json(url, *, data=None, token=None):
    """Request JSON from a fixed Google endpoint using optional form data or bearer token."""
    headers = {'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    encoded = None
    if data is not None:
        encoded = urlencode(data).encode()
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
    request = Request(url, data=encoded, headers=headers)
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read(2 * 1024 * 1024))


def save_token(session, token):
    """Encrypt token data before storing it in the server-side Django session."""
    session['gmail_token'] = cipher().encrypt(json.dumps(token).encode()).decode()


def read_token(session):
    """Decrypt the current session's credentials, returning None for expired key material."""
    from cryptography.fernet import InvalidToken
    encrypted = session.get('gmail_token')
    if not encrypted:
        return None
    try:
        return json.loads(cipher().decrypt(encrypted.encode()).decode())
    except (InvalidToken, ValueError, TypeError):
        session.pop('gmail_token', None)
        return None


def access_token(session):
    """Return a valid access token, refreshing encrypted credentials when necessary."""
    token = read_token(session)
    if not token:
        raise ValueError('Connect Gmail first.')
    if token.get('expires_at', 0) < time.time() + 60:
        refresh = token.get('refresh_token')
        if not refresh:
            raise ValueError('Please reconnect Gmail.')
        updated = request_json(TOKEN_URL, data={'grant_type': 'refresh_token', 'refresh_token': refresh,
                                              'client_id': settings.GMAIL_CLIENT_ID, 'client_secret': settings.GMAIL_CLIENT_SECRET})
        token.update(updated)
        token['expires_at'] = time.time() + int(updated.get('expires_in', 3600))
        save_token(session, token)
    return token['access_token']


def normalized(value):
    """Convert value to lowercase word-separated text for whole-name matching."""
    return ' '.join(re.findall(r'[a-z0-9]+', value.lower()))


def candidate_update(message, applications):
    """Return an unambiguous (application, status) from message, or None.

    Require a company-owned sender domain, a full company name in the current
    subject/snippet, one matched application, and one explicit subject signal.
    Reject terminal states, saved roles, forwarded replies, and stale messages.
    """
    headers = {item.get('name', '').lower(): item.get('value', '') for item in message.get('payload', {}).get('headers', [])}
    subject = headers.get('subject', '')
    if re.match(r'^\s*(re|fw|fwd)\s*:', subject, re.I):
        return None
    sender = parseaddr(headers.get('from', ''))[1].rsplit('@', 1)[-1].lower()
    subject_text = normalized(subject)
    full_text = ' ' + normalized(subject + ' ' + message.get('snippet', '')) + ' '
    signals = {
        'assessment': ['online assessment', 'coding assessment invitation', 'complete your assessment'],
        'interviewing': ['interview invitation', 'invitation to interview', 'schedule your interview'],
        'offer': ['offer of employment', 'internship offer', 'offer letter'],
        'rejected': ['application rejected', 'not moving forward', 'not selected', 'unable to move forward'],
    }
    statuses = [status for status, phrases in signals.items() if any(' '+phrase+' ' in ' '+subject_text+' ' for phrase in phrases)]
    if len(statuses) != 1:
        return None
    matches = []
    for application in applications:
        company = application.internship.company
        domain = (urlparse(company.website).hostname or '').lower().removeprefix('www.')
        company_name = normalized(company.name)
        if len(company_name) < 3 or not domain or not (sender == domain or sender.endswith('.'+domain)):
            continue
        if ' '+company_name+' ' in full_text:
            matches.append(application)
    # Multiple positions at one company require exactly one full role title match.
    if len(matches) > 1:
        matches = [item for item in matches if ' '+normalized(item.internship.title)+' ' in full_text]
    if len(matches) != 1:
        return None
    application = matches[0]
    status = statuses[0]
    if application.status in ['saved', 'offer', 'rejected', 'withdrawn']:
        return None
    if status == 'assessment' and application.status != 'applied':
        return None
    if status == 'interviewing' and application.status not in ['applied', 'assessment']:
        return None
    try:
        received = datetime.fromtimestamp(int(message['internalDate']) / 1000, tz=datetime_timezone.utc)
    except (KeyError, ValueError, OverflowError, OSError):
        return None
    if received < application.last_updated:
        return None
    return application, status


def sync_messages(student, token):
    """Read up to 50 recent messages; store hashes only and update reliable matches.

    Skipped messages are recorded too, avoiding repeated processing. Manual edits
    remain authoritative because each candidate is rechecked while locked.
    """
    profile = request_json(API_URL+'profile', token=token)
    account = profile['emailAddress'].strip().lower()
    query = 'newer_than:30d {"online assessment" "coding assessment invitation" "complete your assessment" "interview invitation" "invitation to interview" "schedule your interview" "internship offer" "offer letter" "offer of employment" "not moving forward" "application rejected" "not selected" "unable to move forward"}'
    response = request_json(API_URL+'messages?'+urlencode({'q':query, 'maxResults':50}), token=token)
    results = dict(updated=0, skipped=0, already_processed=0, more_available=bool(response.get('nextPageToken')))
    # Gmail returns newest first. Process oldest in the batch first for valid stage progression.
    fetched = []
    for item in response.get('messages', []):
        identifier = hashlib.sha256((account+':'+item['id']).encode()).hexdigest()
        if ProcessedGmailMessage.objects.filter(student=student, message_hash=identifier).exists():
            results['already_processed'] += 1
            continue
        message = request_json(API_URL+'messages/'+item['id']+'?format=metadata&metadataHeaders=Subject&metadataHeaders=From', token=token)
        fetched.append((identifier, message))
    for identifier, message in sorted(fetched, key=lambda item:int(item[1].get('internalDate', 0))):
        with transaction.atomic():
            processed, created = ProcessedGmailMessage.objects.get_or_create(student=student, message_hash=identifier)
            if not created:
                results['already_processed'] += 1
                continue
            applications = list(Application.objects.select_for_update().filter(student=student).select_related('internship__company'))
            candidate = candidate_update(message, applications)
            if candidate:
                application, status = candidate
                application.status = status
                # Preserve event ordering for subsequent messages in this batch.
                received = datetime.fromtimestamp(int(message['internalDate']) / 1000, tz=datetime_timezone.utc)
                Application.objects.filter(pk=application.pk).update(status=status, last_updated=received)
                results['updated'] += 1
            else:
                results['skipped'] += 1
    return results
