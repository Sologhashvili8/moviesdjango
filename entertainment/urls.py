from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ListItemViewSet, MovieViewSet, ProfileViewSet,
    ReviewViewSet, UserListViewSet, WatchlistViewSet,
    login_view, logout_view, register_view,
)

router = DefaultRouter()
router.register(r'movies', MovieViewSet, basename='movie')
router.register(r'reviews', ReviewViewSet, basename='review')
router.register(r'watchlist', WatchlistViewSet, basename='watchlist')
router.register(r'lists', UserListViewSet, basename='userlist')
router.register(r'list-items', ListItemViewSet, basename='listitem')
router.register(r'profiles', ProfileViewSet, basename='profile')

urlpatterns = [
    path('auth/login/', login_view, name='api-login'),
    path('auth/logout/', logout_view, name='api-logout'),
    path('auth/register/', register_view, name='api-register'),
    path('', include(router.urls)),
]

"""
Resulting endpoints (router-generated, ViewSet style):

  GET    /api/movies/                       -> list cached movies (search+filter)
  GET    /api/movies/search/?title=...      -> live OMDb search
  GET    /api/movies/<imdb_id>/             -> film detail (poster, cast, rating)
  GET    /api/movies/<imdb_id>/reviews/     -> reviews for a movie
  GET    /api/movies/<imdb_id>/recommendations/ -> Jaccard genre recommendations

  GET    /api/reviews/                      -> list reviews
  POST   /api/reviews/                      -> create review (rating+review+spoiler toggle)
  GET/PUT/PATCH/DELETE /api/reviews/<id>/

  GET    /api/watchlist/                    -> current user's watchlist statuses
  POST   /api/watchlist/                    -> add/track a movie
  PATCH  /api/watchlist/<id>/               -> change status

  GET/POST /api/lists/                      -> custom lists
  POST   /api/lists/<id>/add_movie/         -> add a movie to a list
  GET/POST /api/list-items/                 -> raw list-item management

  GET    /api/profiles/                     -> browse public profiles
  GET    /api/profiles/<username>/          -> author profile stats
  GET    /api/profiles/me/                  -> current user's own profile stats
"""