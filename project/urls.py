# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Named, namespaced URL routes for InternTrack.

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy
from . import views, gmail_views

app_name = 'project'
urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(template_name='project/login.html', next_page=reverse_lazy('project:applications')), name='login'),
    path('logout/', LogoutView.as_view(next_page=reverse_lazy('project:home'), http_method_names=['post', 'options']), name='logout'),
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('internships/', views.InternshipListView.as_view(), name='internships'),
    path('internships/<int:pk>/', views.InternshipDetailView.as_view(), name='internship_detail'),
    path('internships/<int:pk>/save/', views.SaveInternshipView.as_view(), name='save_internship'),
    path('applications/', views.ApplicationListView.as_view(), name='applications'),
    path('applications/<int:pk>/', views.ApplicationDetailView.as_view(), name='application_detail'),
    path('applications/<int:pk>/edit/', views.ApplicationUpdateView.as_view(), name='application_update'),
    path('applications/<int:pk>/delete/', views.ApplicationDeleteView.as_view(), name='application_delete'),
    path('interviews/', views.InterviewListView.as_view(), name='interviews'),
    path('interviews/new/', views.InterviewCreateView.as_view(), name='interview_create'),
    path('interviews/<int:pk>/', views.InterviewDetailView.as_view(), name='interview_detail'),
    path('interviews/<int:pk>/edit/', views.InterviewUpdateView.as_view(), name='interview_update'),
    path('interviews/<int:pk>/delete/', views.InterviewDeleteView.as_view(), name='interview_delete'),
    path('gmail/', gmail_views.GmailSettingsView.as_view(), name='gmail'),
    path('gmail/connect/', gmail_views.GmailConnectView.as_view(), name='gmail_connect'),
    path('gmail/callback/', gmail_views.GmailCallbackView.as_view(), name='gmail_callback'),
    path('gmail/sync/', gmail_views.GmailSyncView.as_view(), name='gmail_sync'),
    path('gmail/disconnect/', gmail_views.GmailDisconnectView.as_view(), name='gmail_disconnect'),
    path('analytics/', views.AnalyticsView.as_view(), name='analytics'),
]
