"""
OMDb API integration.

Docs: http://www.omdbapi.com/
"""
import requests
from django.conf import settings


class OMDbAPIError(Exception):
    pass


def _base_params():
    return {'apikey': settings.OMDB_API_KEY}


def search_titles(query: str, page: int = 1, type_filter: str = None) -> dict:
    """
    Search OMDb by title (partial match). Returns raw OMDb search payload:
    {'Search': [...], 'totalResults': '...', 'Response': 'True'}
    """
    params = _base_params()
    params['s'] = query
    params['page'] = page
    if type_filter:
        params['type'] = type_filter

    resp = requests.get(settings.OMDB_BASE_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    if data.get('Response') == 'False':
        return {'Search': [], 'totalResults': '0', 'Error': data.get('Error', 'Not found')}

    return data


def fetch_by_imdb_id(imdb_id: str) -> dict:
    """
    Fetch full details for a single title by IMDb ID, including plot,
    poster, cast, and ratings.
    """
    params = _base_params()
    params['i'] = imdb_id
    params['plot'] = 'full'

    resp = requests.get(settings.OMDB_BASE_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    if data.get('Response') == 'False':
        raise OMDbAPIError(data.get('Error', 'Title not found'))

    return data


def upsert_movie_from_omdb(payload: dict):
    """
    Create or update a local Movie record from an OMDb detail payload.
    Kept here (rather than in models.py) to keep the model layer free of
    external-API concerns.
    """
    from .models import Movie

    movie, _created = Movie.objects.update_or_create(
        imdb_id=payload.get('imdbID'),
        defaults={
            'title': payload.get('Title', ''),
            'year': payload.get('Year', ''),
            'genre': payload.get('Genre', ''),
            'plot': payload.get('Plot', ''),
            'poster_url': payload.get('Poster', '') if payload.get('Poster') != 'N/A' else '',
            'type': payload.get('Type', 'movie') if payload.get('Type') in ('movie', 'series', 'episode') else 'movie',
        }
    )
    return movie