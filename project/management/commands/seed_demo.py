# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Create labeled synthetic InternTrack examples without replacing existing data.

from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from project.models import Student, Company, Internship, Application, Interview


class Command(BaseCommand):
    """Create a small repeatable demonstration dataset and a passwordless demo account."""

    help = 'Create synthetic demo records. Set the account password separately with changepassword.'

    def add_arguments(self, parser):
        """Allow a dedicated username, which must be clearly marked as a demo account."""
        parser.add_argument('--username', default='demo_interntrack')

    @transaction.atomic
    def handle(self, *args, **options):
        """Add only missing examples; leave existing students and edited demo records intact."""
        username = options['username']
        if not username.startswith('demo_') or len(username) > 150 or not username.isascii() or not all(char.isalnum() or char == '_' for char in username):
            raise CommandError('Use a username starting with demo_ containing only letters, numbers, and underscores (150 characters maximum).')
        user = User.objects.filter(username=username).first()
        if user and not Student.objects.filter(user=user, full_name='InternTrack Demo Student').exists():
            raise CommandError('That username belongs to an existing account; choose another demo_ username.')
        if user is None:
            user = User(username=username)
            user.set_unusable_password()
            user.save()
        student, _ = Student.objects.get_or_create(user=user, defaults={
            'full_name': 'InternTrack Demo Student', 'university': 'Boston University',
            'major': 'Computer Science', 'graduation_year': timezone.localdate().year + 1})
        # All employers and positions below are fictional; example.invalid cannot accept applications.
        companies = ['Cedar Labs', 'Harbor Systems', 'Maple Analytics', 'Beacon Robotics', 'Birch Security', 'Elm Research']
        roles = [
            (0, 'Software Engineering Intern', 'swe', 'Boston, MA', 'saved'),
            (1, 'Backend Engineering Intern', 'swe', 'New York, NY', 'applied'),
            (2, 'Data Science Intern', 'ds', 'Remote', 'assessment'),
            (3, 'Embedded Systems Intern', 'ce', 'Cambridge, MA', 'interviewing'),
            (4, 'Security Engineering Intern', 'cyber', 'Seattle, WA', 'rejected'),
            (5, 'Machine Learning Intern', 'ml', 'Remote', 'offer'),
            (0, 'Platform Engineering Intern', 'swe', 'Austin, TX', 'applied'),
            (1, 'Hardware Engineering Intern', 'ce', 'Boston, MA', 'withdrawn'),
            (2, 'Data Engineering Intern', 'ds', 'Chicago, IL', 'applied'),
            (3, 'Robotics Software Intern', 'swe', 'Cambridge, MA', 'interviewing'),
            (4, 'Security Research Intern', 'cyber', 'Remote', 'saved'),
            (5, 'Research Engineering Intern', 'ml', 'San Francisco, CA', 'assessment'),
        ]
        created_listings = created_applications = created_events = 0
        applications = []
        today = timezone.localdate()
        for index, (company_index, title, category, location, status) in enumerate(roles):
            company, _ = Company.objects.get_or_create(name=companies[company_index] + ' (Demo)', defaults={'industry': 'Fictional demonstration company'})
            internship, created = Internship.objects.get_or_create(external_id=f'demo:interntrack:{index}', defaults={
                'company': company, 'title': title + ' (Demo)', 'category': category,
                'location': location, 'description': 'Synthetic demonstration listing. This is not a real vacancy and cannot accept applications.',
                'application_url': f'https://example.invalid/interntrack-demo/{index}',
                'source': 'manual', 'is_active': False,
                'date_posted': today - timedelta(days=49)})
            created_listings += created
            application, created = Application.objects.get_or_create(student=student, internship=internship, defaults={
                'status': status, 'date_applied': None if status == 'saved' else today - timedelta(days=3 + index * 4),
                'notes': 'Synthetic demonstration record. Use this example to try updates and scheduling.'})
            created_applications += created
            applications.append(application)
        for index, event_type, days, completed in [(2, 'assessment', 3, False), (3, 'technical', 5, False),
                                                  (9, 'recruiter', 2, False), (5, 'technical', -14, True),
                                                  (5, 'behavioral', -7, True), (9, 'behavioral', -1, False)]:
            # Reuse existing events by application/type, preserving edits and avoiding duplicate appointments.
            if not Interview.objects.filter(application=applications[index], event_type=event_type).exists():
                scheduled = timezone.localtime(timezone.now()).replace(hour=14, minute=0, second=0, microsecond=0) + timedelta(days=days)
                Interview.objects.create(application=applications[index], event_type=event_type, scheduled_at=scheduled,
                                         completed=completed, location='Demo video call', notes='Synthetic recruiting event; no real invitation.')
                created_events += 1
        self.stdout.write(self.style.SUCCESS(f'Demo account: {username}. Created {created_listings} listings, {created_applications} applications, {created_events} events.'))
        self.stdout.write('Existing records and passwords were preserved. Demo listings are inactive and clearly labeled.')
        if not user.has_usable_password():
            self.stdout.write(f'Set a private password before login: python manage.py changepassword {username}')
