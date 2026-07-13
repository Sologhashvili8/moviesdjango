from django.db.models import Avg, Count
from rest_framework import serializers

from .models import ListItem, Movie, Review, User, UserList, UserMovie


class UserProfileSerializer(serializers.ModelSerializer):
    """Author profile with aggregate stats."""
    review_count = serializers.SerializerMethodField()
    average_rating_given = serializers.SerializerMethodField()
    watchlist_count = serializers.SerializerMethodField()
    lists_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'bio', 'avatar_url',
            'review_count', 'average_rating_given', 'watchlist_count', 'lists_count',
        ]

    def get_review_count(self, obj):
        return obj.reviews.count()

    def get_average_rating_given(self, obj):
        agg = obj.reviews.aggregate(avg=Avg('rating'))
        return round(agg['avg'], 2) if agg['avg'] is not None else None

    def get_watchlist_count(self, obj):
        return obj.movie_statuses.filter(status='plan_to_watch').count()

    def get_lists_count(self, obj):
        return obj.lists.count()


class MovieListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for search results / list views."""
    average_rating = serializers.ReadOnlyField()
    review_count = serializers.ReadOnlyField()

    class Meta:
        model = Movie
        fields = [
            'id', 'imdb_id', 'title', 'year', 'genre',
            'poster_url', 'type', 'average_rating', 'review_count',
        ]


class MovieDetailSerializer(serializers.ModelSerializer):
    """Full detail serializer: poster, plot, community rating."""
    average_rating = serializers.ReadOnlyField()
    review_count = serializers.ReadOnlyField()

    class Meta:
        model = Movie
        fields = [
            'id', 'imdb_id', 'title', 'year', 'genre', 'plot',
            'poster_url', 'type', 'average_rating', 'review_count',
            'created_at', 'updated_at',
        ]


class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    movie_title = serializers.CharField(source='movie.title', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'user', 'movie', 'movie_title', 'rating',
            'content', 'has_spoiler', 'created_at', 'updated_at',
        ]
        read_only_fields = ['user']

    def validate_rating(self, value):
        if not (1 <= value <= 10):
            raise serializers.ValidationError('Rating must be between 1 and 10.')
        return value

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class UserMovieSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    movie_detail = MovieListSerializer(source='movie', read_only=True)

    class Meta:
        model = UserMovie
        fields = ['id', 'user', 'movie', 'movie_detail', 'status', 'created_at', 'updated_at']
        read_only_fields = ['user']

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class ListItemSerializer(serializers.ModelSerializer):
    movie_detail = MovieListSerializer(source='movie', read_only=True)

    class Meta:
        model = ListItem
        fields = ['id', 'list', 'movie', 'movie_detail', 'order']


class UserListSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    items = ListItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = UserList
        fields = ['id', 'user', 'title', 'is_public', 'items', 'item_count', 'created_at', 'updated_at']
        read_only_fields = ['user']

    def get_item_count(self, obj):
        return obj.items.count()

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)