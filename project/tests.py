# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Verify InternTrack workflows, privacy boundaries, analytics, and imports.

import json
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, Client, override_settings
from django.urls import reverse, resolve, set_script_prefix, get_script_prefix
from django.utils import timezone
from .models import Student, Company, Internship, Application, Interview
from .management.commands.import_simplify import normalize_listing


class WorkflowTests(TestCase):
    """Exercise forms and ownership through the public HTTP interface."""

    @classmethod
    def setUpTestData(cls):
        """Create two independent students and applications for isolation tests."""
        cls.user = User.objects.create_user('student', password='GoodPassword!412')
        cls.other = User.objects.create_user('other', password='OtherPassword!412')
        cls.student = Student.objects.create(user=cls.user, full_name='Student One', university='BU', major='CS', graduation_year=2027)
        cls.other_student = Student.objects.create(user=cls.other, full_name='Student Two', university='BU', major='CE', graduation_year=2028)
        cls.company = Company.objects.create(name='Example Company')
        cls.internship = Internship.objects.create(company=cls.company, title='Software Intern', category='swe', location='Boston, MA', application_url='https://example.com/apply')
        cls.closed = Internship.objects.create(company=cls.company, title='Data Intern', category='ds', location='Remote', application_url='https://example.com/data', is_active=False)
        cls.application = Application.objects.create(student=cls.student, internship=cls.internship)
        cls.private = Application.objects.create(student=cls.other_student, internship=cls.internship, notes='Private recruiting notes')
        cls.event = Interview.objects.create(application=cls.application, event_type='technical', scheduled_at=timezone.now()+timedelta(days=2))
        cls.private_event = Interview.objects.create(application=cls.private, event_type='recruiter', notes='Private interview notes', scheduled_at=timezone.now()+timedelta(days=3))

    def test_public_pages_and_filtering(self):
        """Render public pages and use discovery filters on actual queryset results."""
        for name in ['home', 'internships', 'login', 'register']:
            self.assertEqual(self.client.get(reverse('project:'+name)).status_code, 200)
        url = reverse('project:internships')
        self.assertContains(self.client.get(url), 'Software Intern')
        self.assertNotContains(self.client.get(url), 'Data Intern')
        response = self.client.get(url, {'availability':'all','q':'data','location':'remote','category':'ds','source':'manual','sort':'company'})
        self.assertEqual(list(response.context['internships']), [self.closed])
        self.assertEqual(len(self.client.get(url, {'q':'nothing'}).context['internships']), 0)
        self.assertEqual(self.client.get(url, {'sort':'student__user__password','category':'invalid'}).status_code, 200)
        self.assertContains(self.client.get(reverse('project:internship_detail', args=[self.internship.pk])), 'Visit application page')

    def test_registration_login_logout_and_invalid_forms(self):
        """Register a user and profile together, then exercise Django session login/logout."""
        data = dict(username='newstudent',email='new@example.com',password1='NewPassphrase!412',password2='NewPassphrase!412', full_name='New Student',university='Boston University',major='Data Science',graduation_year=2028)
        response = self.client.post(reverse('project:register'), data)
        self.assertRedirects(response, reverse('project:applications'))
        self.assertEqual(Student.objects.get(user__username='newstudent').full_name, 'New Student')
        self.assertEqual(self.client.get(reverse('project:logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('project:logout')), reverse('project:home'))
        self.assertRedirects(self.client.post(reverse('project:login'), {'username':'newstudent','password':'NewPassphrase!412'}), reverse('project:applications'))
        self.assertEqual(self.client.post(reverse('project:register'), data).status_code, 200)
        self.assertEqual(User.objects.filter(username='newstudent').count(), 1)
        data.update(username='badprofile', graduation_year=1900)
        self.client.post(reverse('project:register'), data)
        self.assertFalse(User.objects.filter(username='badprofile').exists())

    def test_existing_user_profile_completion(self):
        """Allow accounts from older assignments to create their Student safely."""
        user = User.objects.create_user('legacy')
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse('project:applications')), reverse('project:profile'))
        self.assertRedirects(self.client.post(reverse('project:profile'), dict(full_name='Legacy Student',university='BU',major='CS',graduation_year=2027)), reverse('project:applications'))
        self.assertTrue(Student.objects.filter(user=user).exists())
        self.client.post(reverse('project:profile'), dict(full_name='Updated Student',university='BU',major='CS',graduation_year=2028))
        self.assertEqual(Student.objects.filter(user=user).count(), 1)
        self.assertEqual(Student.objects.get(user=user).full_name, 'Updated Student')

    def test_edit_dates_cancel_links_and_feedback(self):
        """Keep native date values visible and return Cancel to the edited record."""
        self.client.force_login(self.user)
        self.application.date_applied = timezone.localdate() - timedelta(days=7)
        self.application.save()
        response = self.client.get(reverse('project:application_update', args=[self.application.pk]))
        self.assertContains(response, 'value="' + self.application.date_applied.isoformat() + '"')
        self.assertEqual(response.context['cancel_url'], reverse('project:application_detail', args=[self.application.pk]))
        response = self.client.post(reverse('project:application_update', args=[self.application.pk]),
                                    {'status': 'applied', 'date_applied': self.application.date_applied.isoformat()}, follow=True)
        self.assertContains(response, 'Application updated.')
        for name in ['interview_update', 'interview_delete']:
            response = self.client.get(reverse('project:' + name, args=[self.event.pk]))
            self.assertEqual(response.context['cancel_url'], reverse('project:interview_detail', args=[self.event.pk]))
        response = self.client.post(reverse('project:interview_delete', args=[self.event.pk]), follow=True)
        self.assertContains(response, 'Recruiting event deleted.')

    def test_first_event_requires_an_application_and_tabs_indicate_selection(self):
        """Explain the first step rather than showing an unusable empty event form."""
        self.client.force_login(self.user)
        self.application.delete()
        response = self.client.get(reverse('project:interview_create'))
        self.assertContains(response, 'Save an internship first')
        self.assertNotContains(response, 'name="application"')
        response = self.client.get(reverse('project:interviews'), {'show': 'completed'})
        self.assertEqual(response.context['show'], 'completed')
        self.assertContains(response, 'aria-current="page"')
        self.assertEqual(self.client.get(reverse('project:interviews'), {'show': 'invalid'}).context['show'], 'upcoming')

    def test_private_routes_require_login(self):
        """Require InternTrack authentication for every private list and object URL."""
        names = [('applications', []), ('profile', []), ('interviews', []), ('analytics', []), ('interview_create', []), ('application_detail', [self.application.pk]), ('application_update', [self.application.pk]), ('application_delete', [self.application.pk]), ('interview_detail', [self.event.pk]), ('interview_update', [self.event.pk]), ('interview_delete', [self.event.pk])]
        for name,args in names:
            with self.subTest(name=name):
                response=self.client.get(reverse('project:'+name,args=args))
                self.assertEqual(response.status_code,302)
                self.assertIn(reverse('project:login'), response.url)

    def test_application_save_update_delete_and_duplicate_protection(self):
        """Exercise POST-only saving, every status, date validation, and cascade deletion."""
        self.client.force_login(self.user)
        url=reverse('project:save_internship',args=[self.closed.pk])
        self.assertEqual(self.client.get(url).status_code,405)
        for _ in range(2):
            self.assertEqual(self.client.post(url).status_code,302)
        self.assertEqual(Application.objects.filter(student=self.student,internship=self.closed).count(),1)
        url=reverse('project:application_update',args=[self.application.pk])
        for status,label in Application.STATUS_CHOICES:
            self.assertEqual(self.client.post(url, {'status':status,'date_applied':timezone.localdate().isoformat(),'notes':'Preparation notes'}).status_code,302)
            self.application.refresh_from_db()
            self.assertEqual(self.application.status,status)
        self.assertEqual(self.client.post(url, {'status':'applied','date_applied':(timezone.localdate()+timedelta(days=1)).isoformat()}).status_code,200)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(student=self.student,internship=self.internship)
        delete=reverse('project:application_delete',args=[self.application.pk])
        self.assertEqual(self.client.get(delete).status_code,200)
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())
        self.assertRedirects(self.client.post(delete),reverse('project:applications'))
        self.assertFalse(Interview.objects.filter(pk=self.event.pk).exists())

    def test_foreign_records_are_inaccessible(self):
        """Return 404 on foreign object reads, edits, and deletions, including POST."""
        self.client.force_login(self.user)
        for name,pk in [('application_detail',self.private.pk),('application_update',self.private.pk),('application_delete',self.private.pk),('interview_detail',self.private_event.pk),('interview_update',self.private_event.pk),('interview_delete',self.private_event.pk)]:
            for method in [self.client.get,self.client.post]:
                with self.subTest(name=name,method=method.__name__):
                    expected = 405 if method.__name__ == 'post' and name.endswith('_detail') else 404
                    self.assertEqual(method(reverse('project:'+name,args=[pk]),{}).status_code,expected)
        for name in ['applications','interviews','analytics']:
            response=self.client.get(reverse('project:'+name))
            self.assertNotContains(response,'Private recruiting notes')
            self.assertNotContains(response,'Private interview notes')
        self.private.refresh_from_db()
        self.assertEqual(self.private.notes,'Private recruiting notes')

    def test_interview_crud_and_foreign_application_rejection(self):
        """Create, read, reassign, complete, and delete events with ownership validation."""
        self.client.force_login(self.user)
        data={'application':self.application.pk,'event_type':'assessment','scheduled_at':(timezone.now()+timedelta(days=4)).strftime('%Y-%m-%dT%H:%M'),'location':'Online','notes':'Prepare'}
        create=reverse('project:interview_create')
        response=self.client.post(create,data)
        event=Interview.objects.get(event_type='assessment')
        self.assertRedirects(response,reverse('project:interview_detail',args=[event.pk]))
        self.assertContains(self.client.get(reverse('project:interview_detail',args=[event.pk])),'Prepare')
        data['application']=self.private.pk
        self.assertEqual(self.client.post(create,data).status_code,200)
        self.assertEqual(Interview.objects.filter(event_type='assessment').count(),1)
        self.assertEqual(self.client.post(reverse('project:interview_update',args=[event.pk]),data).status_code,200)
        data.update(application=self.application.pk,completed='on')
        self.assertEqual(self.client.post(reverse('project:interview_update',args=[event.pk]),data).status_code,302)
        event.refresh_from_db()
        self.assertTrue(event.completed)
        self.assertContains(self.client.get(reverse('project:interviews'),{'show':'completed'}),'Online Assessment')
        self.assertEqual(self.client.post(reverse('project:interview_delete',args=[event.pk])).status_code,302)
        self.assertFalse(Interview.objects.filter(pk=event.pk).exists())

    def test_tracker_filters_and_analytics_definitions(self):
        """Verify current-state rates, distinct interview counting, and real Plotly output."""
        self.client.force_login(self.user)
        self.application.status='offer'
        self.application.date_applied=timezone.localdate()
        self.application.save()
        Interview.objects.create(application=self.application,event_type='behavioral',scheduled_at=timezone.now())
        Application.objects.create(student=self.student,internship=self.closed,status='rejected')
        response=self.client.get(reverse('project:analytics'))
        self.assertEqual(response.context['submitted'],2)
        self.assertEqual(response.context['offer_rate'],50)
        self.assertEqual(response.context['interview_rate'],50)
        self.assertEqual(response.context['undated'],1)
        self.assertEqual(len(response.context['charts']),4)
        self.assertTrue(all('Plotly.newPlot' in chart for chart in response.context['charts']))
        self.assertNotContains(response,'not a valid context variable.')
        response=self.client.get(reverse('project:applications'),{'status':'offer','q':'example','sort':'company'})
        self.assertEqual(list(response.context['applications']),[self.application])

    def test_empty_student_pages(self):
        """Render every empty dashboard without divisions by zero or missing variables."""
        self.client.force_login(self.user)
        self.application.delete()
        for name in ['applications','interviews','analytics']:
            response=self.client.get(reverse('project:'+name))
            self.assertEqual(response.status_code,200)
            self.assertNotContains(response,'not a valid context variable.')
        response=self.client.get(reverse('project:analytics'))
        self.assertEqual(response.context['offer_rate'],0)
        self.assertEqual(response.context['interview_rate'],0)

    def test_csrf_and_safe_redirects(self):
        """Ensure mutation requests require CSRF and login cannot redirect off site."""
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse('project:save_internship',args=[self.closed.pk])).status_code,403)
        response=self.client.post(reverse('project:login'), {'username':'student','password':'GoodPassword!412','next':'https://evil.example'})
        self.assertRedirects(response,reverse('project:applications'))

    def test_deployment_prefix_and_existing_assignment_pages(self):
        """Preserve named URL reversal and existing course application routes."""
        url = reverse('project:internships')
        previous = get_script_prefix()
        try:
            set_script_prefix('/tanishg/')
            response = self.client.get(url, SCRIPT_NAME='/tanishg')
            self.assertContains(response, '/tanishg/project/internships/')
        finally:
            set_script_prefix(previous)
        for url in ['/mini_insta/','/voter_analytics/','/quotes/','/restaurant/main/','/dadjokes/']:
            with self.subTest(url=url):
                self.assertIsNotNone(resolve(url))
                self.assertIn(self.client.get(url).status_code,[200,302])


class ImportTests(TestCase):
    """Exercise repeat imports, malformed sources, updates, and dry runs."""

    def run_import(self, records, **options):
        """Write records to a temporary JSON file and return command output for options."""
        with TemporaryDirectory() as directory:
            path=Path(directory)/'listings.json'
            path.write_text(json.dumps(records))
            output=StringIO()
            call_command('import_simplify',file=str(path),stdout=output,**options)
            return output.getvalue()

    def listing(self, **changes):
        """Build a small upstream-shaped fixture with optional changes."""
        record=dict(id='upstream-1',company_name=' Example   Corp ',title='Software Engineering Intern',url='https://example.org/job',locations=['Boston, MA'],category='Software Engineering',active=True,date_posted=1796256000)
        record.update(changes)
        return record

    def test_duplicate_import_updates_without_losing_applications(self):
        """Repeated source IDs update URLs while preserving the existing listing PK."""
        self.assertIn('created=1',self.run_import([self.listing()]))
        listing=Internship.objects.get()
        self.assertIn('unchanged=1',self.run_import([self.listing()]))
        self.assertIn('updated=1',self.run_import([self.listing(url='https://example.org/new',active=False)]))
        listing.refresh_from_db()
        self.assertEqual(listing.application_url,'https://example.org/new')
        self.assertFalse(listing.is_active)
        self.assertEqual(Internship.objects.count(),1)
        self.assertEqual(Company.objects.count(),1)

    def test_invalid_rows_and_dry_run(self):
        """Skip malformed rows individually and roll back every change in preview mode."""
        records=[None,{},self.listing(url='javascript:alert(1)'),self.listing(locations=[]),self.listing(active='false'),self.listing()]
        self.assertIn('skipped=5',self.run_import(records,dry_run=True))
        self.assertEqual(Internship.objects.count(),0)
        self.assertEqual(Company.objects.count(),0)
        self.assertIn('created=1',self.run_import(records))
        with self.assertRaises(CommandError): self.run_import({'unexpected':'format'})

    def test_case_normalization_url_fallback_and_categories(self):
        """Reuse company names without case changes and match entries lacking source IDs by URL."""
        Company.objects.create(name='EXAMPLE CORP')
        self.run_import([self.listing(id=None),self.listing(id=None)])
        self.assertEqual(Company.objects.count(),1)
        self.assertEqual(Internship.objects.count(),1)
        self.assertEqual(normalize_listing(self.listing(category='Hardware'))[2]['category'],'ce')
        self.assertEqual(normalize_listing(self.listing(category='AI/ML/Data'))[2]['category'],'ml')
        self.assertIsNone(normalize_listing(self.listing(date_posted='not a date'))[2]['date_posted'])

    def test_simplify_attribution_links_on_listing_and_detail(self):
        """Credit the upstream maintainers wherever imported opportunities are displayed."""
        self.run_import([self.listing()])
        listing = Internship.objects.get()
        source_url = 'https://github.com/SimplifyJobs/Summer2027-Internships'
        for url in [reverse('project:internships'), reverse('project:internship_detail', args=[listing.pk])]:
            response = self.client.get(url)
            self.assertContains(response, 'href="' + source_url + '"')
            self.assertContains(response, 'Pitt CSC &amp; Simplify')

    @patch('project.management.commands.import_simplify.urlopen',side_effect=URLError('unavailable'))
    def test_network_failure(self, mocked):
        """Surface network errors as a command failure without fabricating records."""
        with self.assertRaises(CommandError): call_command('import_simplify',stdout=StringIO())
        self.assertFalse(Internship.objects.exists())


@override_settings(GMAIL_CLIENT_ID='test-client', GMAIL_CLIENT_SECRET='test-secret', GMAIL_REDIRECT_URI='http://testserver/project/gmail/callback/', GMAIL_TOKEN_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class GmailTests(TestCase):
    """Test Gmail using synthetic messages and mocked Google HTTP responses."""

    @classmethod
    def setUpTestData(cls):
        """Create one submitted application with a known company website."""
        cls.user=User.objects.create_user('gmailstudent')
        cls.student=Student.objects.create(user=cls.user,full_name='Test Student',university='BU',major='CS',graduation_year=2027)
        cls.company=Company.objects.create(name='Example Company',website='https://www.example.com')
        cls.internship=Internship.objects.create(company=cls.company,title='Software Engineering Intern',category='swe',location='Boston',application_url='https://example.com/job')
        cls.application=Application.objects.create(student=cls.student,internship=cls.internship,status='applied')

    def message(self, subject='Example Company interview invitation', sender='Recruiter <recruiting@example.com>', **changes):
        """Return a synthetic Gmail metadata message with optional changes."""
        record={'id':'test-message','internalDate':str(int((timezone.now()+timedelta(seconds=1)).timestamp()*1000)), 'snippet':'Example Company Software Engineering Intern', 'payload':{'headers':[{'name':'Subject','value':subject},{'name':'From','value':sender}]}}
        record.update(changes)
        return record

    def test_matching_rejects_ambiguity_stale_messages_and_terminal_states(self):
        """Accept one clear company match and skip unsafe automated updates."""
        from .gmail import candidate_update
        records=[self.application]
        self.assertEqual(candidate_update(self.message(),records),(self.application,'interviewing'))
        for message in [self.message(sender='jobs@unrelated.com'),self.message(subject='Example Company newsletter'),self.message(subject='Re: Example Company interview invitation'),self.message(subject='Example Company internship offer and application rejected'),self.message(internalDate='0')]:
            self.assertIsNone(candidate_update(message,records))
        self.application.status='offer'
        self.assertIsNone(candidate_update(self.message(),records))
        self.application.status='applied'
        other=Internship.objects.create(company=self.company,title='Another Intern',category='swe',location='Boston',application_url='https://example.com/another')
        second=Application.objects.create(student=self.student,internship=other,status='applied')
        self.assertIsNone(candidate_update(self.message(snippet='Example Company'),[self.application,second]))
        self.assertEqual(candidate_update(self.message(),[self.application,second])[0],self.application)

    def test_tokens_are_encrypted_and_refreshable(self):
        """Ensure stored session values do not expose access or refresh tokens."""
        from . import gmail
        session={}
        gmail.save_token(session,{'access_token':'private-access','refresh_token':'private-refresh','expires_at':0})
        self.assertNotIn('private-access',session['gmail_token'])
        self.assertNotIn('private-refresh',session['gmail_token'])
        with patch('project.gmail.request_json',return_value={'access_token':'new-access','expires_in':3600}) as request:
            self.assertEqual(gmail.access_token(session),'new-access')
            self.assertEqual(request.call_args.kwargs['data']['grant_type'],'refresh_token')
        self.assertEqual(gmail.read_token(session)['refresh_token'],'private-refresh')
        session['gmail_token']='corrupt ciphertext'
        self.assertIsNone(gmail.read_token(session))

    @override_settings(GMAIL_CLIENT_ID='')
    def test_unconfigured_gmail_is_optional(self):
        """Keep Gmail's explanatory page and the rest of the tracker available."""
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('project:gmail')),'not configured')
        for name in ['gmail_connect','gmail_sync','gmail_disconnect']:
            self.assertRedirects(self.client.post(reverse('project:'+name)),reverse('project:gmail'))
        self.assertEqual(self.client.get(reverse('project:applications')).status_code,200)

    def test_oauth_state_pkce_callback_and_session_ownership(self):
        """Bind authorization to the login session and reject state replays."""
        from . import gmail
        self.client.force_login(self.user)
        response=self.client.post(reverse('project:gmail_connect'))
        self.assertIn('code_challenge_method=S256',response.url)
        self.assertIn('gmail.readonly',response.url)
        flow=self.client.session['gmail_oauth']
        with patch('project.gmail.request_json',return_value={'access_token':'oauth-access','refresh_token':'oauth-refresh','scope':gmail.SCOPE,'expires_in':3600}) as request:
            self.assertRedirects(self.client.get(reverse('project:gmail_callback'),{'state':flow['state'],'code':'one-time-code'}),reverse('project:gmail'))
            self.assertEqual(request.call_args.kwargs['data']['code_verifier'],flow['verifier'])
            self.assertEqual(gmail.read_token(self.client.session)['access_token'],'oauth-access')
        with patch('project.gmail.request_json') as request:
            self.client.get(reverse('project:gmail_callback'),{'state':flow['state'],'code':'replayed'})
            request.assert_not_called()
        self.client.post(reverse('project:gmail_connect'))
        with patch('project.gmail.request_json') as request:
            self.client.get(reverse('project:gmail_callback'),{'state':'wrong','code':'invalid'})
            request.assert_not_called()

    def test_sync_is_idempotent_and_stores_no_message_content(self):
        """Update a reliable match once and persist only the hashed message identity."""
        from . import gmail
        from .models import ProcessedGmailMessage
        message=self.message()
        responses=[{'emailAddress':'synthetic@example.org'},{'messages':[{'id':'test-message'}]},message]
        with patch('project.gmail.request_json',side_effect=responses):
            result=gmail.sync_messages(self.student,'test-token')
        self.assertEqual(result['updated'],1)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status,'interviewing')
        record=ProcessedGmailMessage.objects.get()
        self.assertEqual(len(record.message_hash),64)
        self.assertNotIn('test-message',record.message_hash)
        with patch('project.gmail.request_json',side_effect=responses[:2]):
            result=gmail.sync_messages(self.student,'test-token')
        self.assertEqual(result['already_processed'],1)
        self.assertEqual(result['updated'],0)

    def test_sync_errors_and_disconnect(self):
        """Handle Google failures without breaking pages and always remove local tokens."""
        from . import gmail
        self.client.force_login(self.user)
        session=self.client.session
        gmail.save_token(session,{'access_token':'test-token','expires_at':9999999999})
        session.save()
        with patch('project.gmail.request_json',side_effect=URLError('offline')):
            self.assertRedirects(self.client.post(reverse('project:gmail_sync')),reverse('project:gmail'))
        with patch('project.gmail_views.urlopen',side_effect=URLError('offline')):
            self.assertRedirects(self.client.post(reverse('project:gmail_disconnect')),reverse('project:gmail'))
        self.assertNotIn('gmail_token',self.client.session)
        for name in ['gmail_connect','gmail_sync','gmail_disconnect']:
            self.assertEqual(self.client.get(reverse('project:'+name)).status_code,405)


class EmptyPublicPageTests(TestCase):
    """Verify the public experience before any sample records have been loaded."""

    def test_empty_home_and_discovery(self):
        """Render public landing, search, and registration on an empty database."""
        for name in ['home', 'internships', 'register', 'login']:
            response = self.client.get(reverse('project:'+name))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, 'not a valid context variable.')
        self.assertContains(self.client.get(reverse('project:internships')), 'No opportunities match')


class DemoDataTests(TestCase):
    """Verify synthetic data is isolated, repeatable, and cannot overwrite an account."""

    def test_demo_is_repeatable_and_preserves_records_and_passwords(self):
        """Populate a useful recruiting story without rewriting existing or edited data."""
        existing = Company.objects.create(name='Existing employer', website='https://example.com')
        call_command('seed_demo', stdout=StringIO())
        student = Student.objects.get(user__username='demo_interntrack')
        self.assertFalse(student.user.has_usable_password())
        self.assertEqual(student.application_set.count(), 12)
        self.assertEqual(set(student.application_set.values_list('status', flat=True)), set(dict(Application.STATUS_CHOICES)))
        dates = list(student.application_set.exclude(date_applied=None).values_list('date_applied', flat=True))
        self.assertGreater((max(dates) - min(dates)).days, 28)
        self.assertEqual(Interview.objects.filter(completed=True).count(), 2)
        self.assertEqual(Interview.objects.filter(completed=False, scheduled_at__gt=timezone.now()).count(), 3)
        application = student.application_set.first()
        application.notes = 'My edited demonstration notes'
        application.save()
        student.user.set_password('SyntheticTestPassword!412')
        student.user.save()
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Application.objects.count(), 12)
        self.assertEqual(Interview.objects.count(), 6)
        self.assertEqual(Company.objects.get(pk=existing.pk).website, 'https://example.com')
        application.refresh_from_db()
        student.user.refresh_from_db()
        self.assertEqual(application.notes, 'My edited demonstration notes')
        self.assertTrue(student.user.check_password('SyntheticTestPassword!412'))

    def test_demo_is_labeled_and_excluded_from_active_opportunities(self):
        """Never advertise synthetic records as active vacancies or provide fake apply links."""
        call_command('seed_demo', stdout=StringIO())
        self.assertFalse(Internship.objects.filter(is_active=True).exists())
        response = self.client.get(reverse('project:internships'))
        self.assertEqual(response.context['paginator'].count, 0)
        response = self.client.get(reverse('project:internships'), {'availability': 'demo', 'category': 'ds', 'location': 'Remote'})
        self.assertEqual(response.context['paginator'].count, 1)
        self.assertContains(response, 'Synthetic example')
        listing = Internship.objects.first()
        response = self.client.get(reverse('project:internship_detail', args=[listing.pk]))
        self.assertContains(response, 'not a real opening')
        self.assertNotContains(response, 'href="https://example.invalid/')
        self.client.force_login(User.objects.get(username='demo_interntrack'))
        response = self.client.get(reverse('project:analytics'))
        self.assertContains(response, 'Demonstration account')
        self.assertEqual(response.context['submitted'], 10)
        self.assertEqual(response.context['offer_rate'], 10)
        self.assertEqual(response.context['interview_rate'], 30)

    def test_demo_rejects_existing_accounts_and_ambiguous_names(self):
        """Leave existing user accounts intact and require clearly marked demo usernames."""
        User.objects.create_user('demo_existing')
        for username in ['demo_existing', 'personal_account', 'demo_bad/name']:
            with self.assertRaises(CommandError):
                call_command('seed_demo', username=username, stdout=StringIO())
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Internship.objects.count(), 0)


class SimplifySyncTests(TestCase):
    """Test scheduled synchronization using mocked complete source snapshots."""

    def listing(self, source_id='sync-1', **changes):
        """Return a valid upstream record, applying the supplied field changes."""
        record = dict(id=source_id, company_name='Sync Employer', title='Software Intern',
                      url='https://example.org/' + source_id, locations=['Boston, MA'],
                      category='Software Engineering', terms=['Summer 2027'],
                      active=True, is_visible=True)
        record.update(changes)
        return record

    def sync(self, records, **options):
        """Run sync with records as the complete mocked network response."""
        output = StringIO()
        with patch('project.management.commands.import_simplify.urlopen') as download:
            download.return_value.__enter__.return_value.read.return_value = json.dumps(records).encode()
            call_command('import_simplify', sync=True, stdout=output, **options)
        return output.getvalue()

    def test_add_update_close_remove_and_reopen_preserve_applications(self):
        """Keep listing IDs and student records while updating the source lifecycle."""
        self.sync([self.listing(), self.listing('sync-2')])
        first = Internship.objects.get(external_id='simplify:sync-1')
        second = Internship.objects.get(external_id='simplify:sync-2')
        user = User.objects.create_user('sync_student')
        student = Student.objects.create(user=user, full_name='Sync Student', university='BU', major='CS', graduation_year=2027)
        application = Application.objects.create(student=student, internship=second, status='interviewing', notes='Keep my notes')
        event = Interview.objects.create(application=application, event_type='technical', scheduled_at=timezone.now())
        changed = self.listing(title='Updated Role', url='https://example.org/updated')
        result = self.sync([changed, self.listing('sync-2', active=False), self.listing('sync-3')])
        self.assertIn('created=1', result)
        self.assertIn('deactivated=1', result)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.application_url, 'https://example.org/updated')
        self.assertEqual(first.title, 'Updated Role')
        self.assertFalse(second.is_active)
        application.refresh_from_db()
        self.assertEqual(application.internship_id, second.pk)
        self.assertEqual(application.status, 'interviewing')
        self.assertEqual(application.notes, 'Keep my notes')
        self.assertTrue(Interview.objects.filter(pk=event.pk).exists())
        self.sync([changed, self.listing('sync-3')])
        self.assertTrue(Internship.objects.filter(pk=second.pk, is_active=False).exists())
        self.sync([self.listing('sync-3')])
        first.refresh_from_db()
        self.assertFalse(first.is_active)
        self.sync([changed, self.listing('sync-2'), self.listing('sync-3')])
        second.refresh_from_db()
        self.assertTrue(second.is_active)
        self.assertEqual(Internship.objects.count(), 3)
        self.assertIn('unchanged=3', self.sync([changed, self.listing('sync-2'), self.listing('sync-3')]))

    def test_only_open_visible_summer_2027_roles_are_created(self):
        """Exclude closed, invisible, historical, and unknown-term opportunities."""
        self.sync([self.listing(), self.listing('old', terms=['Summer 2026']),
                   self.listing('closed', active=False), self.listing('hidden', is_visible=False),
                   self.listing('unknown', terms=['N/A'])])
        self.assertEqual(list(Internship.objects.values_list('external_id', flat=True)), ['simplify:sync-1'])
        self.sync([self.listing(is_visible=False), self.listing('old', terms=['Summer 2026'])])
        self.assertFalse(Internship.objects.get().is_active)

    def test_invalid_snapshots_do_not_change_existing_listings(self):
        """Reject empty, malformed, incomplete, and conflicting snapshots before writes."""
        self.sync([self.listing()])
        missing_flag = self.listing()
        missing_flag.pop('is_visible')
        bad_snapshots = [[], {}, [None], [{}], [missing_flag], [self.listing(id=None)],
                         [self.listing(terms='Summer 2027')], [self.listing(active='true')],
                         [self.listing(), self.listing()],
                         [self.listing(), self.listing('other', url='https://example.org/sync-1')]]
        for records in bad_snapshots:
            with self.subTest(records=records):
                with self.assertRaises(CommandError):
                    self.sync(records)
                self.assertEqual(Internship.objects.count(), 1)
                self.assertTrue(Internship.objects.get().is_active)
        with patch('project.management.commands.import_simplify.urlopen') as download:
            download.return_value.__enter__.return_value.read.return_value = b'[{truncated'
            with self.assertRaises(CommandError):
                call_command('import_simplify', sync=True, stdout=StringIO())
        self.assertTrue(Internship.objects.get().is_active)

    def test_failed_downloads_do_not_deactivate_listings(self):
        """Leave active records alone on connection failures and incomplete reads."""
        from http.client import IncompleteRead
        self.sync([self.listing()])
        for error in [URLError('offline'), IncompleteRead(b'[', 100)]:
            with patch('project.management.commands.import_simplify.urlopen', side_effect=error):
                with self.assertRaises(CommandError):
                    call_command('import_simplify', sync=True, stdout=StringIO())
            self.assertTrue(Internship.objects.get().is_active)

    def test_manual_and_demo_records_are_not_adopted_or_deactivated(self):
        """Preserve user-created entries even if their URL matches an upstream job."""
        call_command('seed_demo', stdout=StringIO())
        company = Company.objects.create(name='Manual Employer')
        manual = Internship.objects.create(company=company, title='My manually entered role', category='swe',
                                           location='Remote', source='manual', application_url='https://example.org/sync-1')
        Internship.objects.create(company=company, title='Legacy source label', category='swe',
                                  location='Boston', source='simplify', application_url='https://example.org/legacy')
        before = list(Internship.objects.order_by('pk').values())
        result = self.sync([self.listing()])
        self.assertIn('skipped=1', result)
        self.assertEqual(list(Internship.objects.order_by('pk').values()), before)
        manual.refresh_from_db()
        self.assertTrue(manual.is_active)
        self.assertIsNone(manual.external_id)

    def test_managed_url_fallback_preserves_existing_primary_key(self):
        """Reuse importer-owned URLs when the source changes a listing's identifier."""
        self.sync([self.listing()])
        original = Internship.objects.get()
        self.sync([self.listing('new-id', url='https://example.org/sync-1')])
        self.assertEqual(Internship.objects.count(), 1)
        self.assertEqual(Internship.objects.get().pk, original.pk)
        self.assertEqual(Internship.objects.get().external_id, 'simplify:new-id')

    def test_sync_dry_run_rolls_back_additions_and_deactivations(self):
        """Preview a changed snapshot without altering records or companies."""
        self.sync([self.listing()])
        before = list(Internship.objects.values())
        result = self.sync([self.listing('new', company_name='New Employer')], dry_run=True)
        self.assertIn('deactivated=1', result)
        self.assertIn('rolled back', result)
        self.assertEqual(list(Internship.objects.values()), before)
        self.assertFalse(Company.objects.filter(name='New Employer').exists())

    def test_sync_rejects_file_and_limit_options(self):
        """Do not infer removals from a potentially partial file or limited import."""
        for options in [{'file': '/tmp/partial.json'}, {'limit': 1}]:
            with self.assertRaises(CommandError):
                call_command('import_simplify', sync=True, stdout=StringIO(), **options)

    def test_database_failure_rolls_back_the_whole_sync(self):
        """Undo earlier updates if saving a later listing fails."""
        self.sync([self.listing()])
        original = Internship.objects.get()
        original_save = Internship.save

        def fail_new_listing(instance, *args, **kwargs):
            """Simulate a database error for the second source record only."""
            if instance.external_id == 'simplify:new':
                raise RuntimeError('Simulated save failure')
            return original_save(instance, *args, **kwargs)

        with patch('project.models.Internship.save', new=fail_new_listing):
            with self.assertRaises(RuntimeError):
                self.sync([self.listing(title='Changed'), self.listing('new', company_name='New Employer')])
        original.refresh_from_db()
        self.assertEqual(original.title, 'Software Intern')
        self.assertTrue(original.is_active)
        self.assertEqual(Internship.objects.count(), 1)
        self.assertFalse(Company.objects.filter(name='New Employer').exists())
