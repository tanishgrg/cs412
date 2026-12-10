# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Register the InternTrack Django application.

from django.apps import AppConfig


class ProjectConfig(AppConfig):
    """Use stable BigAutoField primary keys on local and BU Django versions."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'project'
