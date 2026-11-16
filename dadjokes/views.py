# Tanish Gurung
# BU Username: tanishg
# CS412 Assignment 9
# Views for HTML pages and REST API.

from django.shortcuts import render, get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import Joke, Picture
from .serializers import JokeSerializer, PictureSerializer


def random_page(request):
    """Display a random joke and picture."""
    joke = Joke.objects.order_by('?').first()
    picture = Picture.objects.order_by('?').first()
    return render(request, 'dadjokes/random.html', {
        'joke': joke,
        'picture': picture
    })


def jokes_page(request):
    """Display all jokes."""
    return render(request, 'dadjokes/jokes.html', {
        'jokes': Joke.objects.all()
    })


def joke_page(request, pk):
    """Display a specific joke identified by pk."""
    joke = get_object_or_404(Joke, pk=pk)
    return render(request, 'dadjokes/jokes.html', {
        'jokes': [joke]
    })


def pictures_page(request):
    """Display all pictures."""
    return render(request, 'dadjokes/pictures.html', {
        'pictures': Picture.objects.all()
    })


def picture_page(request, pk):
    """Display a specific picture identified by pk."""
    picture = get_object_or_404(Picture, pk=pk)
    return render(request, 'dadjokes/pictures.html', {
        'pictures': [picture]
    })


@api_view(['GET'])
def api_random(request):
    """Return a randomly selected joke as JSON."""
    joke = Joke.objects.order_by('?').first()
    if joke is None:
        return Response({'error': 'No jokes found'}, status=404)
    return Response(JokeSerializer(joke).data)


@api_view(['GET'])
def api_random_picture(request):
    """Return a randomly selected picture as JSON."""
    picture = Picture.objects.order_by('?').first()
    if picture is None:
        return Response({'error': 'No pictures found'}, status=404)
    return Response(PictureSerializer(picture).data)


@api_view(['GET', 'POST'])
def api_jokes(request):
    """Return all jokes or create a joke using POST."""
    if request.method == 'POST':
        serializer = JokeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=400)

    jokes = Joke.objects.all()
    return Response(JokeSerializer(jokes, many=True).data)


@api_view(['GET'])
def api_joke(request, pk):
    """Return a joke identified by pk as JSON."""
    joke = get_object_or_404(Joke, pk=pk)
    return Response(JokeSerializer(joke).data)


@api_view(['GET'])
def api_pictures(request):
    """Return all pictures as JSON."""
    pictures = Picture.objects.all()
    return Response(PictureSerializer(pictures, many=True).data)


@api_view(['GET'])
def api_picture(request, pk):
    """Return a picture identified by pk as JSON."""
    picture = get_object_or_404(Picture, pk=pk)
    return Response(PictureSerializer(picture).data)