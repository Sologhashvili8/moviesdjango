from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """Custom user with profile fields for the entertainment platform."""
    bio = models.TextField(blank=True, default='')
    avatar_url = models.URLField(blank=True, default='')

    def __str__(self):
        return self.username


class Movie(models.Model):
    """A cached representation of an OMDb title."""

    TYPE_CHOICES = (
        ('movie', 'Movie'),
        ('series', 'Series'),
        ('episode', 'Episode'),
    )

    imdb_id = models.CharField(max_length=20, unique=True, db_index=True)
    title = models.CharField(max_length=255)
    year = models.CharField(max_length=10, blank=True, default='')
    genre = models.CharField(
        max_length=255, blank=True, default='',
        help_text='Comma-separated genre list, e.g. "Action, Sci-Fi"'
    )
    plot = models.TextField(blank=True, default='')
    poster_url = models.URLField(blank=True, default='')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='movie')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return f'{self.title} ({self.year})'

    def genre_set(self):
        """Return genres as a normalized set of lowercase strings."""
        if not self.genre:
            return set()
        return {g.strip().lower() for g in self.genre.split(',') if g.strip()}

    @property
    def average_rating(self):
        agg = self.reviews.aggregate(avg=models.Avg('rating'))
        return round(agg['avg'], 2) if agg['avg'] is not None else None

    @property
    def review_count(self):
        return self.reviews.count()


class UserMovie(models.Model):
    """Tracks a user's relationship/status with a movie (watchlist etc.)."""

    STATUS_CHOICES = (
        ('plan_to_watch', 'Plan to Watch'),
        ('watching', 'Watching'),
        ('watched', 'Watched'),
        ('dropped', 'Dropped'),
        ('favorite', 'Favorite'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='movie_statuses')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='user_statuses')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='plan_to_watch')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'movie')
        ordering = ['-updated_at']

    def __str__(self):
        return f'{self.user} - {self.movie} [{self.status}]'


class Review(models.Model):
    """A user's rating and written review of a movie."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    content = models.TextField(blank=True, default='')
    has_spoiler = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'movie')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} rated {self.movie}: {self.rating}/10'


class UserList(models.Model):
    """A custom, user-curated collection of movies."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='lists')
    title = models.CharField(max_length=255)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f'{self.title} ({self.user})'


class ListItem(models.Model):
    """A movie placed within a UserList, with manual ordering."""

    list = models.ForeignKey(UserList, on_delete=models.CASCADE, related_name='items')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='list_items')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('list', 'movie')
        ordering = ['order']

    def __str__(self):
        return f'{self.movie} in {self.list}'