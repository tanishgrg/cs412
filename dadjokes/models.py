# Tanish Gurung
# BU Username: tanishg
# CS412 Assignment 9
# Models for jokes and pictures.

from django.db import models


class Joke(models.Model):
    """Store a joke, contributor, and creation time."""

    text = models.TextField()
    contributor = models.CharField(max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """Return the joke's text."""
        return self.text


class Picture(models.Model):
    """Store a picture URL, contributor, and creation time."""

    image_url = models.URLField(max_length=500)
    contributor = models.CharField(max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """Return the picture URL."""
        return self.image_url