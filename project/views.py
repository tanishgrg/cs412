# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: InternTrack discovery, account, tracking, event, and analytics views.

from django.contrib import messages
from textwrap import wrap
from django.contrib.auth import login
from django.contrib.messages.views import SuccessMessageMixin
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    TemplateView, FormView, ListView, DetailView, CreateView, UpdateView, DeleteView
)
from .forms import RegistrationForm, StudentForm, ApplicationForm, InterviewForm
from .models import Student, Internship, Application, Interview
import plotly.graph_objects as go


class StudentRequiredMixin(LoginRequiredMixin):
    """Use InternTrack login and ask existing Django users to complete a profile."""

    login_url = reverse_lazy('project:login')

    def dispatch(self, request, *args, **kwargs):
        """Check request authentication and profile before accessing private records."""
        if request.user.is_authenticated and not Student.objects.filter(user=request.user).exists():
            return redirect('project:profile')
        return super().dispatch(request, *args, **kwargs)


class HomeView(TemplateView):
    """Introduce the platform with live listing counts."""

    template_name = 'project/home.html'

    def get_context_data(self, **kwargs):
        """Add the number of currently active opportunities to kwargs context."""
        context = super().get_context_data(**kwargs)
        context['listing_count'] = Internship.objects.filter(is_active=True).count()
        return context


class RegisterView(View):
    """Create a user and Student together using familiar Django forms."""

    def get(self, request):
        """Display blank registration and profile forms for request."""
        return render(request, 'project/register.html', {'form': RegistrationForm(), 'profile_form': StudentForm()})

    def post(self, request):
        """Validate request data and atomically create the account and profile."""
        form = RegistrationForm(request.POST)
        profile_form = StudentForm(request.POST)
        if form.is_valid() and profile_form.is_valid():
            with transaction.atomic():
                user = form.save()
                student = profile_form.save(commit=False)
                student.user = user
                student.save()
            login(request, user)
            messages.success(request, 'Welcome to InternTrack. Your next opportunity starts here.')
            return redirect('project:applications')
        return render(request, 'project/register.html', {'form': form, 'profile_form': profile_form})


class ProfileView(LoginRequiredMixin, SuccessMessageMixin, FormView):
    """Create or update the current user's Student using a ModelForm."""

    login_url = reverse_lazy('project:login')
    http_method_names = ['get', 'post', 'head', 'options']
    form_class = StudentForm
    template_name = 'project/form.html'
    extra_context = {'title': 'Your student profile'}
    success_url = reverse_lazy('project:applications')
    success_message = 'Student profile saved.'

    def get_form_kwargs(self):
        """Bind the form to the current user's profile, if one exists."""
        kwargs = super().get_form_kwargs()
        kwargs['instance'] = Student.objects.filter(user=self.request.user).first()
        return kwargs

    def form_valid(self, form):
        """Save form's profile for the logged-in user only."""
        form.instance.user = self.request.user
        form.save()
        return super().form_valid(form)


class InternshipListView(ListView):
    """Search and filter public listings with stable pagination."""

    model = Internship
    template_name = 'project/internships.html'
    context_object_name = 'internships'
    paginate_by = 18

    def get_queryset(self):
        """Filter listings using validated GET choices and text search."""
        listings = Internship.objects.select_related('company')
        query = self.request.GET.get('q', '').strip()
        if query:
            listings = listings.filter(Q(title__icontains=query) | Q(company__name__icontains=query) | Q(description__icontains=query))
        location = self.request.GET.get('location', '').strip()
        if location:
            listings = listings.filter(location__icontains=location)
        category = self.request.GET.get('category')
        if category in dict(Internship.CATEGORY_CHOICES):
            listings = listings.filter(category=category)
        source = self.request.GET.get('source')
        if source in dict(Internship.SOURCE_CHOICES):
            listings = listings.filter(source=source)
        if self.request.GET.get('availability') == 'demo':
            listings = listings.filter(external_id__startswith='demo:')
        elif self.request.GET.get('availability') != 'all':
            listings = listings.filter(is_active=True).exclude(external_id__startswith='demo:')
        ordering = {'company': 'company__name', 'deadline': 'deadline'}.get(self.request.GET.get('sort'), '-date_added')
        return listings.order_by(ordering, 'pk')

    def get_context_data(self, **kwargs):
        """Add filter choices, current values, and pagination parameters."""
        context = super().get_context_data(**kwargs)
        context['categories'] = Internship.CATEGORY_CHOICES
        context['sources'] = Internship.SOURCE_CHOICES
        selected = self.request.GET.dict()
        selected.setdefault('q', '')
        selected.setdefault('location', '')
        context['selected'] = selected
        params = self.request.GET.copy()
        params.pop('page', None)
        context['query_string'] = params.urlencode()
        return context


class InternshipDetailView(DetailView):
    """Display a public opportunity and the viewer's saved application."""

    queryset = Internship.objects.select_related('company')
    template_name = 'project/internship_detail.html'
    context_object_name = 'internship'

    def get_context_data(self, **kwargs):
        """Include only the application owned by the authenticated viewer."""
        context = super().get_context_data(**kwargs)
        context['tracked_application'] = None
        if self.request.user.is_authenticated:
            context['tracked_application'] = Application.objects.filter(student__user=self.request.user, internship=self.object).first()
        return context


class SaveInternshipView(StudentRequiredMixin, View):
    """Save an opportunity on POST; the database also enforces uniqueness."""

    def post(self, request, pk):
        """Create or reuse request.user's application for internship pk."""
        internship = get_object_or_404(Internship, pk=pk)
        application, created = Application.objects.get_or_create(student=request.user.student, internship=internship)
        messages.success(request, 'Opportunity saved.' if created else 'This opportunity is already in your tracker.')
        return redirect('project:application_detail', pk=application.pk)


class OwnedApplicationMixin(StudentRequiredMixin):
    """Restrict every object lookup to the logged-in student's records."""

    model = Application

    def get_queryset(self):
        """Return owned applications with related listing data."""
        return Application.objects.filter(student__user=self.request.user).select_related('internship__company', 'student')


class ApplicationListView(OwnedApplicationMixin, ListView):
    """Show the personal tracker, summary statistics, and upcoming events."""

    template_name = 'project/applications.html'
    context_object_name = 'applications'

    def get_queryset(self):
        """Apply optional status/search filters and allowlisted sorting."""
        records = super().get_queryset()
        status = self.request.GET.get('status')
        if status in dict(Application.STATUS_CHOICES):
            records = records.filter(status=status)
        query = self.request.GET.get('q', '').strip()
        if query:
            records = records.filter(Q(internship__title__icontains=query) | Q(internship__company__name__icontains=query))
        ordering = {'company': 'internship__company__name', 'applied': '-date_applied', 'status': 'status'}.get(self.request.GET.get('sort'), '-last_updated')
        return records.order_by(ordering, 'pk')

    def get_context_data(self, **kwargs):
        """Summarize all owned applications independently of table filters."""
        context = super().get_context_data(**kwargs)
        records = Application.objects.filter(student__user=self.request.user)
        context['total'] = records.count()
        context['submitted'] = records.exclude(status='saved').count()
        context['offers'] = records.filter(status='offer').count()
        context['statuses'] = Application.STATUS_CHOICES
        selected = self.request.GET.dict()
        selected.setdefault('q', '')
        context['selected'] = selected
        context['upcoming'] = Interview.objects.filter(
            application__student__user=self.request.user,
            completed=False,
            scheduled_at__gte=timezone.now(),
        ).select_related('application__internship__company').order_by('scheduled_at')[:4]
        return context


class ApplicationDetailView(OwnedApplicationMixin, DetailView):
    """Display private notes and all events for an owned application."""

    template_name = 'project/application_detail.html'
    context_object_name = 'application'


class ApplicationUpdateView(OwnedApplicationMixin, SuccessMessageMixin, UpdateView):
    """Edit the existing tracking fields using a ModelForm."""

    form_class = ApplicationForm
    template_name = 'project/form.html'
    extra_context = {'title': 'Update application'}
    success_message = 'Application updated.'

    def get_context_data(self, **kwargs):
        """Keep cancellation on the application being edited."""
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse('project:application_detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        """Return to the edited application's detail page."""
        return reverse('project:application_detail', kwargs={'pk': self.object.pk})


class ApplicationDeleteView(OwnedApplicationMixin, SuccessMessageMixin, DeleteView):
    """Confirm deletion before removing an application and its events."""

    template_name = 'project/confirm_delete.html'
    success_url = reverse_lazy('project:applications')
    success_message = 'Application and its recruiting events deleted.'

    def get_context_data(self, **kwargs):
        """Return to this application when deletion is canceled."""
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse('project:application_detail', kwargs={'pk': self.object.pk})
        return context


class OwnedInterviewMixin(StudentRequiredMixin):
    """Restrict recruiting event access through the application owner."""

    model = Interview

    def get_queryset(self):
        """Return request user's events with related company information."""
        return Interview.objects.filter(application__student__user=self.request.user).select_related('application__internship__company', 'application__student')


class InterviewListView(OwnedInterviewMixin, ListView):
    """Display future, past, and completed events with an optional filter."""

    template_name = 'project/interviews.html'
    context_object_name = 'interviews'

    def get_queryset(self):
        """Filter events by the requested time bucket."""
        events = super().get_queryset()
        self.show = self.request.GET.get('show', 'upcoming')
        if self.show not in ['upcoming', 'past', 'completed', 'all']:
            self.show = 'upcoming'
        if self.show == 'upcoming':
            events = events.filter(completed=False, scheduled_at__gte=timezone.now())
        elif self.show == 'past':
            events = events.filter(scheduled_at__lt=timezone.now())
        elif self.show == 'completed':
            events = events.filter(completed=True)
        return events.order_by('scheduled_at', 'pk')

    def get_context_data(self, **kwargs):
        """Identify the selected event tab for clear navigation feedback."""
        context = super().get_context_data(**kwargs)
        context['show'] = self.show
        return context


class InterviewDetailView(OwnedInterviewMixin, DetailView):
    """Display one private recruiting event."""

    template_name = 'project/interview_detail.html'
    context_object_name = 'interview'


class InterviewFormMixin:
    """Supply the authenticated user to both event create and update forms."""

    form_class = InterviewForm
    template_name = 'project/form.html'
    extra_context = {'title': 'Recruiting event', 'hint': 'Times use Eastern time. An event does not automatically change application status.'}

    def get_context_data(self, **kwargs):
        """Explain missing applications and keep Cancel within recruiting events."""
        context = super().get_context_data(**kwargs)
        context['needs_application'] = not context['form'].fields['application'].queryset.exists()
        event = getattr(self, 'object', None)
        if event:
            context['cancel_url'] = reverse('project:interview_detail', kwargs={'pk': event.pk})
        else:
            context['cancel_url'] = reverse('project:interviews')
        return context

    def get_form_kwargs(self):
        """Pass the current user into InterviewForm's restricted selector."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_initial(self):
        """Preselect a requested application only if the current user owns it."""
        initial = super().get_initial()
        pk = self.request.GET.get('application', '')
        if pk.isdecimal() and Application.objects.filter(pk=pk, student__user=self.request.user).exists():
            initial['application'] = pk
        return initial

    def get_success_url(self):
        """Open the saved event's detail page."""
        return reverse('project:interview_detail', kwargs={'pk': self.object.pk})


class InterviewCreateView(StudentRequiredMixin, InterviewFormMixin, SuccessMessageMixin, CreateView):
    """Schedule an event for one of the current student's applications."""

    model = Interview
    success_message = 'Recruiting event created.'


class InterviewUpdateView(OwnedInterviewMixin, InterviewFormMixin, SuccessMessageMixin, UpdateView):
    """Update a private event, including marking it completed."""

    success_message = 'Recruiting event updated.'


class InterviewDeleteView(OwnedInterviewMixin, SuccessMessageMixin, DeleteView):
    """Confirm and delete an owned recruiting event."""

    template_name = 'project/confirm_delete.html'
    success_url = reverse_lazy('project:interviews')
    success_message = 'Recruiting event deleted.'

    def get_context_data(self, **kwargs):
        """Return to the selected event when deletion is canceled."""
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse('project:interview_detail', kwargs={'pk': self.object.pk})
        return context


class AnalyticsView(StudentRequiredMixin, TemplateView):
    """Build Plotly reports from the current student's actual records."""

    template_name = 'project/analytics.html'

    def get_context_data(self, **kwargs):
        """Add current recruiting metrics and four charts for the logged-in student."""
        context = super().get_context_data(**kwargs)
        applications = Application.objects.filter(student__user=self.request.user)
        submitted = applications.exclude(status='saved')
        submitted_count = submitted.count()
        offers = submitted.filter(status='offer').count()
        interview_count = submitted.filter(
            interview__event_type__in=['technical', 'behavioral', 'recruiter']
        ).distinct().count()

        context['total'] = applications.count()
        context['submitted'] = submitted_count
        context['offers'] = offers
        context['undated'] = submitted.filter(date_applied__isnull=True).count()
        context['offer_rate'] = 0
        context['interview_rate'] = 0
        if submitted_count:
            context['offer_rate'] = round(100 * offers / submitted_count, 1)
            context['interview_rate'] = round(100 * interview_count / submitted_count, 1)

        status_counts = dict(applications.values_list('status').annotate(total=Count('id')))
        status_labels = []
        status_values = []
        for value, label in Application.STATUS_CHOICES:
            count = status_counts.get(value, 0)
            if count:
                status_labels.append(label)
                status_values.append(count)

        status_chart = go.Figure(go.Pie(
            labels=status_labels,
            values=status_values,
            hole=.55,
            marker_colors=['#356b54', '#94ad73', '#c79d43', '#7d9eaf', '#bd6255', '#8b8897', '#bac9a8'],
        ))
        status_chart.update_layout(
            legend={'orientation': 'h', 'y': -.05, 'x': 0, 'font': {'size': 10}}
        )

        dates = applications.exclude(date_applied__isnull=True).values('date_applied')
        dates = dates.annotate(total=Count('id')).order_by('date_applied')
        date_values = [str(row['date_applied']) for row in dates]
        date_labels = [row['date_applied'].strftime('%b %d<br>%Y') for row in dates]
        date_chart = go.Figure(go.Bar(
            x=date_values, y=[row['total'] for row in dates], marker_color='#356b54'
        ))
        # Display at most five date labels so they stay readable on a phone.
        step = max(1, (len(dates) + 4) // 5)
        date_chart.update_xaxes(
            type='category', tickmode='array', tickangle=0,
            tickvals=date_values[::step], ticktext=date_labels[::step],
        )

        outcome_chart = go.Figure(go.Bar(
            x=['Offer received', 'Rejected', 'Withdrawn', 'In progress'],
            y=[offers, submitted.filter(status='rejected').count(),
               submitted.filter(status='withdrawn').count(),
               submitted.filter(status__in=['applied', 'assessment', 'interviewing']).count()],
            marker_color=['#356b54', '#bd6255', '#8b8897', '#c79d43'],
        ))

        companies = applications.values('internship__company__name').annotate(total=Count('id'))
        companies = companies.order_by('-total', 'internship__company__name')[:10]
        company_chart = go.Figure(go.Bar(
            y=['<br>'.join(wrap(row['internship__company__name'], 18)) for row in companies],
            x=[row['total'] for row in companies],
            orientation='h', marker_color='#356b54',
        ))
        company_chart.update_yaxes(autorange='reversed', automargin=True)
        company_chart.update_xaxes(dtick=1)

        charts = [
            (status_chart, 'Current application statuses'),
            (date_chart, 'Applications by recorded date'),
            (outcome_chart, 'Current outcomes<br>of submitted applications'),
            (company_chart, 'Applications by company (top 10)'),
        ]
        context['charts'] = []
        for index, (chart, title) in enumerate(charts):
            chart.update_layout(
                title={'text': title, 'font': {'size': 15}},
                template='plotly_white', font={'family': 'Arial'}, height=380,
                margin={'l': 45, 'r': 25, 't': 75, 'b': 90}, autosize=True,
            )
            chart.update_yaxes(dtick=1)
            context['charts'].append(chart.to_html(
                full_html=False, include_plotlyjs=(index == 0),
                config={'responsive': True, 'displaylogo': False},
            ))
        return context
