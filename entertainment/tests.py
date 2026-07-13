"""
Unit tests for the pure-Python Jaccard genre-similarity recommendation engine.
Run with: python manage.py test entertainment
"""
from django.test import TestCase

from .recommendations import (
    build_user_genre_profile, get_recommendation_variant,
    jaccard_similarity, normalize_rating, recommend_movies,
)


class JaccardSimilarityTests(TestCase):
    def test_identical_sets(self):
        self.assertEqual(jaccard_similarity({'action', 'sci-fi'}, {'action', 'sci-fi'}), 1.0)

    def test_disjoint_sets(self):
        self.assertEqual(jaccard_similarity({'action'}, {'romance'}), 0.0)

    def test_partial_overlap(self):
        # {action, sci-fi} vs {action, drama} -> intersection=1, union=3
        self.assertAlmostEqual(jaccard_similarity({'action', 'sci-fi'}, {'action', 'drama'}), 1 / 3)

    def test_both_empty(self):
        self.assertEqual(jaccard_similarity(set(), set()), 0.0)


class ProfileBuildingTests(TestCase):
    def test_union_of_genres(self):
        profile = build_user_genre_profile([{'action', 'sci-fi'}, {'drama'}, {'action'}])
        self.assertEqual(profile, {'action', 'sci-fi', 'drama'})


class RatingNormalizationTests(TestCase):
    def test_none_rating_is_neutral(self):
        self.assertEqual(normalize_rating(None), 0.5)

    def test_max_rating(self):
        self.assertEqual(normalize_rating(10, scale_max=10), 1.0)

    def test_clamping(self):
        self.assertEqual(normalize_rating(15, scale_max=10), 1.0)


class RecommendMoviesTests(TestCase):
    def setUp(self):
        self.user_profile = {'action', 'sci-fi'}
        self.candidates = [
            {'title': 'Genre Match High Rated', 'genres': {'action', 'sci-fi'}, 'average_rating': 9.0},
            {'title': 'Genre Match Low Rated', 'genres': {'action', 'sci-fi'}, 'average_rating': 2.0},
            {'title': 'Partial Match', 'genres': {'action', 'comedy'}, 'average_rating': 8.0},
            {'title': 'No Match', 'genres': {'romance'}, 'average_rating': 10.0},
        ]

    def test_genre_only_variant_excludes_zero_overlap(self):
        results = recommend_movies(self.user_profile, self.candidates, rating_weighted=False)
        titles = [c['title'] for c, _ in results]
        self.assertNotIn('No Match', titles)
        self.assertEqual(titles[0], 'Genre Match High Rated')  
        self.assertIn('Genre Match Low Rated', titles)

    def test_rating_weighted_variant_reorders_by_rating(self):
        results = recommend_movies(self.user_profile, self.candidates, rating_weighted=True, rating_weight=0.4)
        titles = [c['title'] for c, _ in results]
        
        self.assertLess(titles.index('Genre Match High Rated'), titles.index('Genre Match Low Rated'))

    def test_top_n_truncation(self):
        results = recommend_movies(self.user_profile, self.candidates, rating_weighted=True, top_n=2)
        self.assertEqual(len(results), 2)


class VariantSelectionTests(TestCase):
    def test_odd_seed_is_rating_weighted(self):
        self.assertEqual(get_recommendation_variant(7), 'genre_rating_weighted')

    def test_even_seed_is_genre_only(self):
        self.assertEqual(get_recommendation_variant(8), 'genre_only')
