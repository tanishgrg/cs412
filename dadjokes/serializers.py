# Tanish Gurung
# BU Username: tanishg
# CS412 Assignment 9
# Serializers for Joke and Picture models.

from rest_framework import serializers
from .models import Joke, Picture


class JokeSerializer(serializers.ModelSerializer):
    """Convert Joke objects to and from JSON."""

    class Meta:
        model = Joke
        fields = ['id', 'text', 'contributor', 'timestamp']
        read_only_fields = ['id', 'timestamp']


class PictureSerializer(serializers.ModelSerializer):
    """Convert Picture objects to and from JSON."""

    class Meta:
        model = Picture
        fields = ['id', 'image_url', 'contributor', 'timestamp']
        read_only_fields = ['id', 'timestamp']