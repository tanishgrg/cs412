# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Defines the database models for InternTrack, an internship discovery and application tracking platform.

from django.db import models
from django.contrib.auth.models import User


class Student(models.Model):
    """Represents a student using InternTrack."""

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=100)
    university = models.CharField(max_length=150)
    major = models.CharField(max_length=100)
    graduation_year = models.PositiveIntegerField()

    def __str__(self):
        """Return the student's full name."""
        return self.full_name


class Company(models.Model):
    """Represents a company offering internship opportunities."""

    name = models.CharField(max_length=150, unique=True)
    website = models.URLField(blank=True)
    industry = models.CharField(max_length=100, blank=True)
    logo_url = models.URLField(blank=True)

    def __str__(self):
        """Return the company's name."""
        return self.name


class Internship(models.Model):
    """Represents an internship opportunity offered by a company."""

    CATEGORY_CHOICES = [
        ('swe', 'Software Engineering'),
        ('ce', 'Computer Engineering'),
        ('ds', 'Data Science'),
        ('ml', 'AI / Machine Learning'),
        ('cyber', 'Cybersecurity'),
        ('other', 'Other'),
    ]

    SOURCE_CHOICES = [
        ('simplify', 'Simplify'),
        ('zero2sudo', 'Zero2sudo'),
        ('manual', 'Manually Added'),
        ('other', 'Other'),
    ]

    external_id = models.CharField(max_length=150, unique=True, null=True, blank=True)
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES
    )
    location = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    application_url = models.URLField(max_length=1000)
    source = models.CharField(
        max_length=20, choices=SOURCE_CHOICES, default='manual'
    )
    date_posted = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    date_added = models.DateTimeField(auto_now_add=True)

    @property
    def is_demo(self):
        """Identify synthetic examples without presenting them as real openings."""
        return bool(self.external_id and self.external_id.startswith('demo:'))

    def __str__(self):
        """Return the company name and internship title."""
        return f"{self.company.name} - {self.title}"


class Application(models.Model):
    """Tracks a student's progress for a specific internship."""

    STATUS_CHOICES = [
        ('saved', 'Saved'),
        ('applied', 'Applied'),
        ('assessment', 'Online Assessment'),
        ('interviewing', 'Interviewing'),
        ('offer', 'Offer Received'),
        ('rejected', 'Rejected'),
        ('withdrawn', 'Withdrawn'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    internship = models.ForeignKey(Internship, on_delete=models.CASCADE)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='saved'
    )
    date_applied = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    date_created = models.DateTimeField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        """Prevent duplicate applications by the same student."""

        constraints = [
            models.UniqueConstraint(
                fields=['student', 'internship'],
                name='unique_student_internship'
            )
        ]

    def __str__(self):
        """Return the student, internship, and application status."""
        return (
            f"{self.student.full_name} - "
            f"{self.internship} - {self.get_status_display()}"
        )


class Interview(models.Model):
    """Represents a scheduled recruiting event for an application."""

    EVENT_CHOICES = [
        ('technical', 'Technical Interview'),
        ('behavioral', 'Behavioral Interview'),
        ('recruiter', 'Recruiter Screen'),
        ('assessment', 'Online Assessment'),
        ('deadline', 'Application Deadline'),
        ('other', 'Other'),
    ]

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE
    )
    event_type = models.CharField(
        max_length=20, choices=EVENT_CHOICES
    )
    scheduled_at = models.DateTimeField()
    location = models.CharField(max_length=300, blank=True)
    notes = models.TextField(blank=True)
    completed = models.BooleanField(default=False)

    def __str__(self):
        """Return the event type and associated internship."""
        return (
            f"{self.get_event_type_display()} - "
            f"{self.application.internship}"
        )


class ProcessedGmailMessage(models.Model):
    """Remember processed Gmail IDs without retaining email addresses or content."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    message_hash = models.CharField(max_length=64)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Process each account/message combination once per student."""

        constraints = [models.UniqueConstraint(fields=['student', 'message_hash'], name='unique_student_gmail_message')]
