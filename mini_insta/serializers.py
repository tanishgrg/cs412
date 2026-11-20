# Author: Tanish Gurung (tanishg@bu.edu)
# Description: Defines serializers for the Mini Insta REST API.

from rest_framework import serializers
from .models import Profile, Post, Photo


class ProfileSerializer(serializers.ModelSerializer):
    """Convert Profile objects into JSON."""

    class Meta:
        model = Profile
        fields = [
            'id',
            'username',
            'display_name',
            'profile_image_url',
            'bio_text',
            'join_date',
        ]


class PhotoSerializer(serializers.ModelSerializer):
    """Convert Photo objects into JSON."""

    image_url = serializers.SerializerMethodField()

    def get_image_url(self, obj):
        """Return the absolute URL of a photo."""
        url = obj.get_image_url()
        request = self.context.get('request')

        if request and url:
            return request.build_absolute_uri(url)

        return url

    class Meta:
        model = Photo
        fields = ['id', 'image_url']


class PostSerializer(serializers.ModelSerializer):
    """Convert Post objects and their photos into JSON."""

    profile = ProfileSerializer(read_only=True)
    photos = PhotoSerializer(
        source='get_all_photos',
        many=True,
        read_only=True
    )

    class Meta:
        model = Post
        fields = [
            'id',
            'profile',
            'timestamp',
            'caption',
            'photos',
        ]


class CreatePostSerializer(serializers.ModelSerializer):
    """Deserialize data used to create a new post."""

    image_url = serializers.URLField(
        required=False,
        allow_blank=True
    )

    class Meta:
        model = Post
        fields = ['id', 'caption', 'image_url']

    def create(self, validated_data):
        """Create a post and its optional associated photo."""
        image_url = validated_data.pop('image_url', '')
        post = Post.objects.create(**validated_data)

        if image_url:
            Photo.objects.create(
                post=post,
                image_url=image_url
            )

        return post