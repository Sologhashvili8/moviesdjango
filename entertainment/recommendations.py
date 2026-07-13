"""
Genre-Similarity Recommendation Engine
=======================================

Pure-Python implementation (no numpy/pandas) of a Jaccard-similarity based
recommender that suggests movies similar to a user's taste profile.

Variant selected: seed % 2 == 1  ->  GENRE + RATING-WEIGHTED

This means candidate similarity is not just plain Jaccard overlap between
genre sets; it is additionally weighted by how well the community/user has
rated the candidate movie, so a movie that shares genres AND is well-rated
ranks above one that merely shares genres.
"""

from typing import Iterable, List, Optional, Sequence, Tuple


def jaccard_similarity(set_a: set, set_b: set) -> float:
    """
    Classic Jaccard similarity coefficient between two sets:

        J(A, B) = |A ∩ B| / |A ∪ B|

    Returns 0.0 if both sets are empty (defined edge case to avoid division
    by zero) since there is no meaningful overlap to measure.
    """
    if not set_a and not set_b:
        return 0.0

    intersection = set_a & set_b
    union = set_a | set_b

    if not union:
        return 0.0

    return len(intersection) / len(union)


def build_user_genre_profile(watched_genre_sets: Iterable[set]) -> set:
    """
    Build a single aggregated "taste profile" genre set from a collection
    of genre-sets the user has watched/liked/rated highly.

    This is a union of all genres the user engages with -- a simple but
    effective taste fingerprint for pure-Python similarity comparison.
    """
    profile = set()
    for genre_set in watched_genre_sets:
        profile |= genre_set
    return profile


def normalize_rating(rating: Optional[float], scale_max: float = 10.0) -> float:
    """
    Normalize a rating (0-scale_max) into a 0.0-1.0 weight.
    Missing/None ratings are treated as neutral (0.5) so an un-rated movie
    is not unfairly punished, but also doesn't get a boost.
    """
    if rating is None:
        return 0.5
    rating = max(0.0, min(float(rating), scale_max))
    return rating / scale_max


def recommend_movies(
    user_profile_genres: set,
    candidates: Sequence[dict],
    top_n: int = 10,
    rating_weighted: bool = True,
    rating_weight: float = 0.4,
) -> List[Tuple[dict, float]]:
    """
    Rank candidate movies by similarity to a user's genre taste profile.

    Parameters
    ----------
    user_profile_genres : set
        Aggregated genre set representing the user's taste (see
        build_user_genre_profile).
    candidates : Sequence[dict]
        Each candidate dict must contain:
            - 'genres': set[str]                (required)
            - 'average_rating': float | None     (required if rating_weighted)
            - anything else the caller wants to carry through (id, title...)
    top_n : int
        Number of top recommendations to return.
    rating_weighted : bool
        Variant switch. True => genre + rating-weighted (seed % 2 == 1).
        False => genre-only (seed % 2 == 0).
    rating_weight : float
        How much the normalized rating contributes to the final score,
        between 0 and 1. Only used when rating_weighted=True.
        Final score = (1 - rating_weight) * jaccard + rating_weight * norm_rating

    Returns
    -------
    List of (candidate_dict, score) tuples, sorted by score descending,
    truncated to top_n. Ties broken by title alphabetically for determinism.
    """
    if not (0.0 <= rating_weight <= 1.0):
        raise ValueError("rating_weight must be between 0.0 and 1.0")

    scored: List[Tuple[dict, float]] = []

    for candidate in candidates:
        candidate_genres = candidate.get('genres', set())
        jaccard_score = jaccard_similarity(user_profile_genres, candidate_genres)

        if rating_weighted:
            norm_rating = normalize_rating(candidate.get('average_rating'))
            final_score = (1 - rating_weight) * jaccard_score + rating_weight * norm_rating
        else:
            final_score = jaccard_score

        
        if jaccard_score == 0.0 and not rating_weighted:
            continue

        scored.append((candidate, final_score))

    scored.sort(key=lambda pair: (-pair[1], pair[0].get('title', '')))

    return scored[:top_n]


def get_recommendation_variant(seed: int) -> str:
    """Utility to report which variant a given seed maps to."""
    return 'genre_rating_weighted' if seed % 2 == 1 else 'genre_only'
