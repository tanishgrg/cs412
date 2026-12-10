
# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Configures the Django admin interface for managing InternTrack's database records.

from django.contrib import admin
from .models import Student, Company, Internship, Application, Interview


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    """Configure the admin interface for student records."""

    list_display = ('full_name', 'university', 'major', 'graduation_year')
    search_fields = ('full_name', 'university', 'major')


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    """Configure the admin interface for company records."""

    list_display = ('name', 'industry', 'website')
    search_fields = ('name', 'industry')


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    """Configure the admin interface for internship listings."""

    list_display = ('title', 'company', 'category', 'location',
                    'source', 'date_posted', 'is_active')
    list_filter = ('category', 'source', 'is_active')
    search_fields = ('title', 'company__name', 'location')


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    """Configure the admin interface for application records."""

    list_display = ('student', 'internship', 'status', 'date_applied')
    list_filter = ('status',)
    search_fields = ('student__full_name', 'internship__title',
                     'internship__company__name')


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    """Configure the admin interface for recruiting events."""

    list_display = ('application', 'event_type', 'scheduled_at', 'completed')
    list_filter = ('event_type', 'completed')
    search_fields = ('application__student__full_name',
                     'application__internship__title')
