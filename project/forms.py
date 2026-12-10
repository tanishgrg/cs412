# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: ModelForms for InternTrack profiles, applications, and recruiting events.

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Student, Application, Interview


class RegistrationForm(UserCreationForm):
    """Register a Django user with the student's contact email."""

    email = forms.EmailField(required=True)

    class Meta:
        """Select the public account fields."""

        model = User
        fields = ['username', 'email', 'password1', 'password2']


class StudentForm(forms.ModelForm):
    """Collect the existing Student model's profile fields."""

    class Meta:
        """Expose student details, never the owning user."""

        model = Student
        fields = ['full_name', 'university', 'major', 'graduation_year']

    def clean_graduation_year(self):
        """Validate the graduation year against a reasonable range."""
        year = self.cleaned_data['graduation_year']
        if not 2000 <= year <= timezone.localdate().year + 15:
            raise forms.ValidationError('Enter a graduation year between 2000 and 15 years from now.')
        return year


class ApplicationForm(forms.ModelForm):
    """Edit tracking details without changing ownership or the internship."""

    class Meta:
        """Select tracking fields and a native date input."""

        model = Application
        fields = ['status', 'date_applied', 'notes']
        widgets = {'date_applied': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
                   'notes': forms.Textarea(attrs={'rows': 5})}

    def clean_date_applied(self):
        """Reject a future application date, which would distort analytics."""
        value = self.cleaned_data['date_applied']
        if value and value > timezone.localdate():
            raise forms.ValidationError('The application date cannot be in the future.')
        return value


class InterviewForm(forms.ModelForm):
    """Limit the application selector to records owned by the supplied user."""

    class Meta:
        """Use the existing recruiting event fields."""

        model = Interview
        fields = ['application', 'event_type', 'scheduled_at', 'location', 'notes', 'completed']
        widgets = {'scheduled_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
                   'notes': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, user, **kwargs):
        """Use user to restrict submitted application IDs as well as displayed choices."""
        super().__init__(*args, **kwargs)
        self.fields['application'].queryset = Application.objects.filter(
            student__user=user).select_related('internship__company', 'student')
        self.fields['scheduled_at'].help_text = 'Enter the time in America/New_York (Eastern time).'
