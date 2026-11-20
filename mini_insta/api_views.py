# Author: Tanish Gurung (tanishg@bu.edu)
# Description: Defines authenticated REST API views for Mini Insta.

from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate

from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied

from .models import Profile
from .serializers import (
    ProfileSerializer,
    PostSerializer,
    CreatePostSerializer,
)


class LoginAPIView(APIView):
    """Authenticate a user and return their token and profile ID."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """Validate login credentials and return authentication data."""
        username = request.data.get('username')
        password = request.data.get('password')

        user = authenticate(
            username=username,
            password=password
        )

        if user is None:
            return Response(
                {'error': 'Invalid username or password'},
                status=401
            )

        profile = get_object_or_404(Profile, user=user)
        token, created = Token.objects.get_or_create(user=user)

        return Response({
            'token': token.key,
            'profile_id': profile.pk,
        })


class ProfileListAPIView(generics.ListAPIView):
    """Return a list of all profiles."""

    queryset = Profile.objects.all()
    serializer_class = ProfileSerializer
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]


class ProfileDetailAPIView(generics.RetrieveAPIView):
    """Return a single profile by its primary key."""

    queryset = Profile.objects.all()
    serializer_class = ProfileSerializer
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]


class ProfilePostsAPIView(generics.ListCreateAPIView):
    """Read and create posts for a specific profile."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return posts belonging to the requested profile."""
        profile = get_object_or_404(
            Profile, pk=self.kwargs['pk']
        )
        return profile.get_all_posts()

    def get_serializer_class(self):
        """Select the serializer based on the request method."""
        if self.request.method == 'POST':
            return CreatePostSerializer

        return PostSerializer

    def perform_create(self, serializer):
        """Create a post only for the authenticated user's profile."""
        profile = get_object_or_404(
            Profile, pk=self.kwargs['pk']
        )

        if profile.user != self.request.user:
            raise PermissionDenied(
                'You cannot create posts for another profile.'
            )

        serializer.save(profile=profile)


class ProfileFeedAPIView(generics.ListAPIView):
    """Return the authenticated user's feed."""

    serializer_class = PostSerializer
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return posts from profiles the user follows."""
        profile = get_object_or_404(
            Profile, pk=self.kwargs['pk']
        )

        if profile.user != self.request.user:
            raise PermissionDenied(
                'You cannot access another profile feed.'
            )

        return profile.get_post_feed()