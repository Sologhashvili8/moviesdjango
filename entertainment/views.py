import json

from django.contrib.auth import authenticate, login, logout
from django.db.models import Avg, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import ListItem, Movie, Review, User, UserList, UserMovie
from .recommendations import build_user_genre_profile, recommend_movies
from .serializers import (
    ListItemSerializer, MovieDetailSerializer, MovieListSerializer,
    ReviewSerializer, UserListSerializer, UserMovieSerializer, UserProfileSerializer,
)
from .services import OMDbAPIError, fetch_by_imdb_id, search_titles, upsert_movie_from_omdb


class MoviePagination(PageNumberPagination):
    """35 per page = a 7-wide x 5-tall grid on the 'Get All' browse view."""
    page_size = 35
    page_size_query_param = 'page_size'
    max_page_size = 35


class MovieViewSet(viewsets.ModelViewSet):
    """
    Movies are primarily populated via OMDb search/detail lookups and cached
    locally. Lookup is by imdb_id rather than the numeric PK, matching the
    required `/api/movies/<imdb_id>/` endpoint shape.
    """
    queryset = Movie.objects.all()
    lookup_field = 'imdb_id'
    lookup_value_regex = '[a-zA-Z0-9]+'
    pagination_class = MoviePagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type', 'year']
    search_fields = ['title', 'genre']
    ordering_fields = ['title', 'year', 'genre', 'avg_rating']

    def get_queryset(self):
        qs = Movie.objects.all()
        if self.action == 'list':
            qs = qs.annotate(avg_rating=Avg('reviews__rating'))
        return qs

    def get_serializer_class(self):
        if self.action in ('retrieve',):
            return MovieDetailSerializer
        return MovieListSerializer

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated()]
        return [IsAuthenticatedOrReadOnly()]

    @action(detail=False, methods=['get'])
    def search(self, request):
        """
        GET /api/movies/search/?title=<query>&page=1

        Searches OMDb live, and returns raw candidate results without
        necessarily persisting them (a follow-up GET on the detail endpoint
        will fetch + cache full details for a chosen title).
        """
        query = request.query_params.get('title') or request.query_params.get('q')
        if not query:
            return Response(
                {'detail': 'Provide a `title` query parameter to search.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        page = int(request.query_params.get('page', 1))
        type_filter = request.query_params.get('type')

        try:
            data = search_titles(query, page=page, type_filter=type_filter)
        except Exception as exc:
            return Response({'detail': f'OMDb request failed: {exc}'}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(data)

    def retrieve(self, request, *args, **kwargs):
        """
        GET /api/movies/<imdb_id>/

        Serves from local cache if present; otherwise fetches from OMDb,
        caches it, and serves the fresh copy. This satisfies "film detail
        (poster, cast, rating)" without hammering the external API.
        """
        imdb_id = kwargs.get(self.lookup_field)
        movie = Movie.objects.filter(imdb_id=imdb_id).first()

        if movie is None:
            try:
                payload = fetch_by_imdb_id(imdb_id)
            except OMDbAPIError as exc:
                return Response({'detail': str(exc)}, status=status.HTTP_404_NOT_FOUND)
            except Exception as exc:
                return Response({'detail': f'OMDb request failed: {exc}'}, status=status.HTTP_502_BAD_GATEWAY)

            movie = upsert_movie_from_omdb(payload)
            
            serializer = self.get_serializer(movie)
            data = serializer.data
            data['cast'] = payload.get('Actors', '')
            data['director'] = payload.get('Director', '')
            data['imdb_rating'] = payload.get('imdbRating', '')
            data['runtime'] = payload.get('Runtime', '')
            return Response(data)

        serializer = self.get_serializer(movie)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def reviews(self, request, imdb_id=None):
        """GET /api/movies/<imdb_id>/reviews/"""
        movie = get_object_or_404(Movie, imdb_id=imdb_id)
        reviews_qs = movie.reviews.all().order_by('-created_at')
        serializer = ReviewSerializer(reviews_qs, many=True, context={'request': request})
        return Response({
            'movie': movie.title,
            'average_rating': movie.average_rating,
            'review_count': movie.review_count,
            'results': serializer.data,
        })

    @action(detail=True, methods=['get'])
    def recommendations(self, request, imdb_id=None):
        """
        GET /api/movies/<imdb_id>/recommendations/

        Genre-similarity recommendations (Jaccard) relative to this single
        movie's genre set, weighted by each candidate's community rating
        (variant: genre + rating-weighted).
        """
        movie = get_object_or_404(Movie, imdb_id=imdb_id)
        source_genres = movie.genre_set()

        candidates = []
        for other in Movie.objects.exclude(pk=movie.pk):
            candidates.append({
                'id': other.id,
                'imdb_id': other.imdb_id,
                'title': other.title,
                'genres': other.genre_set(),
                'average_rating': other.average_rating,
            })

        top_n = int(request.query_params.get('top_n', 10))
        ranked = recommend_movies(
            user_profile_genres=source_genres,
            candidates=candidates,
            top_n=top_n,
            rating_weighted=True,
            rating_weight=0.4,
        )

        results = [
            {**candidate, 'genres': sorted(candidate['genres']), 'score': round(score, 4)}
            for candidate, score in ranked
        ]
        return Response({'based_on': movie.title, 'variant': 'genre_rating_weighted', 'results': results})


class ReviewViewSet(viewsets.ModelViewSet):
    """
    POST /api/reviews/  (rating + review text + spoiler toggle)
    Full CRUD also exposed for the review's own author.
    """
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['movie', 'has_spoiler', 'rating', 'user']
    ordering_fields = ['created_at', 'rating']

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated()]
        return [IsAuthenticatedOrReadOnly()]

    def get_queryset(self):
        qs = super().get_queryset()
        
        if self.action == 'list' and self.request.query_params.get('hide_spoilers') == 'true':
            qs = qs.filter(has_spoiler=False)
        return qs


class WatchlistViewSet(viewsets.ModelViewSet):
    """
    GET /api/watchlist/ -- the authenticated user's tracked movies
    (also supports create/update/destroy to manage statuses:
    plan_to_watch, watching, watched, dropped, favorite).
    """
    serializer_class = UserMovieSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status']

    def get_queryset(self):
        return UserMovie.objects.filter(user=self.request.user)


class UserListViewSet(viewsets.ModelViewSet):
    """Custom curated lists ('Best of 2026', 'Comfort Watches', etc.)."""
    serializer_class = UserListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['is_public']

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated()]
        return [IsAuthenticatedOrReadOnly()]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            return UserList.objects.filter(Q(is_public=True) | Q(user=user))
        return UserList.objects.filter(is_public=True)

    @action(detail=True, methods=['post'])
    def add_movie(self, request, pk=None):
        """POST /api/lists/<id>/add_movie/  {movie: <id>, order: <int>}"""
        user_list = self.get_object()
        if user_list.user_id != request.user.id:
            return Response({'detail': 'Not your list.'}, status=status.HTTP_403_FORBIDDEN)

        serializer = ListItemSerializer(data={**request.data, 'list': user_list.id})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ListItemViewSet(viewsets.ModelViewSet):
    serializer_class = ListItemSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        return ListItem.objects.filter(list__user=self.request.user) if self.request.user.is_authenticated \
            else ListItem.objects.filter(list__is_public=True)


class ProfileViewSet(viewsets.ReadOnlyModelViewSet):
    """Author profile with aggregate stats (bio, avatar, review/watchlist counts)."""
    queryset = User.objects.all()
    serializer_class = UserProfileSerializer
    lookup_field = 'username'

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)


@ensure_csrf_cookie
def index(request):
    """Serves the single-page frontend and guarantees a CSRF cookie is set."""
    return render(request, 'index.html')


@require_POST
def login_view(request):
    """POST {username, password} -> establishes a session (sets sessionid cookie)."""
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

    username = payload.get('username', '')
    password = payload.get('password', '')

    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({'detail': 'Invalid username or password.'}, status=401)

    login(request, user)
    return JsonResponse({'username': user.username, 'id': user.id})


@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({'detail': 'Logged out.'})


@require_POST
def register_view(request):
    """POST {username, password, email?} -> creates a user and logs them in."""
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

    username = (payload.get('username') or '').strip()
    password = payload.get('password') or ''
    email = payload.get('email', '')

    if not username or not password:
        return JsonResponse({'detail': 'username and password are required.'}, status=400)
    if len(password) < 6:
        return JsonResponse({'detail': 'Password must be at least 6 characters.'}, status=400)
    if User.objects.filter(username=username).exists():
        return JsonResponse({'detail': 'That username is already taken.'}, status=400)

    user = User.objects.create_user(username=username, password=password, email=email)
    login(request, user)
    return JsonResponse({'username': user.username, 'id': user.id})