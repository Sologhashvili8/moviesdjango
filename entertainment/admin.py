from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ListItem, Movie, Review, User, UserList, UserMovie


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Profile', {'fields': ('bio', 'avatar_url')}),
    )


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ('title', 'year', 'genre', 'type', 'average_rating', 'review_count')
    search_fields = ('title', 'imdb_id', 'genre')
    list_filter = ('type',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('user', 'movie', 'rating', 'has_spoiler', 'created_at')
    list_filter = ('has_spoiler', 'rating')


@admin.register(UserMovie)
class UserMovieAdmin(admin.ModelAdmin):
    list_display = ('user', 'movie', 'status', 'updated_at')
    list_filter = ('status',)


@admin.register(UserList)
class UserListAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'is_public', 'updated_at')


@admin.register(ListItem)
class ListItemAdmin(admin.ModelAdmin):
    list_display = ('list', 'movie', 'order')
