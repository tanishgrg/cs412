# Tanish Gurung
# BU Username: tanishg
# CS412 Assignment 9
# URL patterns for dadjokes pages and REST API.

from django.urls import path
from . import views

urlpatterns = [
    path('', views.random_page),
    path('random', views.random_page),
    path('jokes', views.jokes_page),
    path('joke/<int:pk>', views.joke_page),
    path('pictures', views.pictures_page),
    path('picture/<int:pk>', views.picture_page),

    path('api/', views.api_random),
    path('api/random', views.api_random),
    path('api/jokes', views.api_jokes),
    path('api/joke/<int:pk>', views.api_joke),
    path('api/pictures', views.api_pictures),
    path('api/picture/<int:pk>', views.api_picture),
    path('api/random_picture', views.api_random_picture),
]