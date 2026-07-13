# MovieHub — Entertainment Platform API

Django REST Framework backend for a movie discovery / review / watchlist
platform built on top of the OMDb API.

**Architecture variant:** ViewSet-based (odd seed)
**Recommendation variant:** Genre + rating-weighted Jaccard similarity (seed % 2 == 1)

## Setup

```bash
pip install -r requirements.txt

# set your OMDb API key (get one free at https://www.omdbapi.com/apikey.aspx)
export DJANGO_OMDB_KEY=your_key_here   # or edit OMDB_API_KEY in moviehub/settings.py

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Run tests (covers the Jaccard recommendation engine):

```bash
python manage.py test entertainment
```

## Models

| Model      | Purpose                                                   |
|------------|------------------------------------------------------------|
| `User`     | Custom `AbstractUser` + `bio`, `avatar_url`                |
| `Movie`    | Cached OMDb title: `imdb_id`, `title`, `year`, `genre`, `plot`, `poster_url`, `type` |
| `UserMovie`| Watchlist/status tracking per user (`plan_to_watch`, `watching`, `watched`, `dropped`, `favorite`) |
| `Review`   | `rating` (1-10) + `content` + `has_spoiler` toggle          |
| `UserList` | Custom curated collection (`title`, `is_public`)            |
| `ListItem` | Ordered movie entry within a `UserList`                     |

## Endpoints (ViewSet / router-generated)

| Method | Path | Description |
|---|---|---|
| GET | `/api/movies/search/?title=` | Live OMDb search |
| GET | `/api/movies/<imdb_id>/` | Film detail — poster, cast, rating (cached locally after first fetch) |
| GET | `/api/movies/<imdb_id>/reviews/` | All reviews + community average for a movie |
| GET | `/api/movies/<imdb_id>/recommendations/` | Genre-similarity recommendations (see below) |
| POST | `/api/reviews/` | Create a review (rating + text + spoiler toggle) |
| GET | `/api/watchlist/` | Current user's watchlist / statuses |
| GET/POST | `/api/lists/` | Custom lists; `POST /api/lists/<id>/add_movie/` to add items |
| GET | `/api/profiles/<username>/` | Author profile + stats |
| GET | `/api/profiles/me/` | Current user's own profile stats |

Full route list is documented in `entertainment/urls.py`.

## Signature feature — Genre-Similarity Recommendation

Implemented in `entertainment/recommendations.py`, **pure Python** (no numpy/pandas):

- `jaccard_similarity(set_a, set_b)` — `|A ∩ B| / |A ∪ B|`
- Variant selected: **genre + rating-weighted**
  `final_score = (1 - w) * jaccard + w * normalized_rating`, `w = 0.4` by default
- `recommend_movies(...)` ranks and returns the top-N candidates

This keeps the core similarity logic fully unit-testable and independent of
Django/ORM/OMDb, per `entertainment/tests.py`.
