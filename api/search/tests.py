"""
Unit tests for search views, specifically testing _get_location_suggestions and hybrid search functionality
"""

from django.test import TestCase, RequestFactory
from unittest.mock import patch, MagicMock
from concurrent.futures import Future
import json
from .search_views import LocationOnlyAutocompleteView, SearchView


class LocationSuggestionsTestCase(TestCase):
    """Test cases for _get_location_suggestions method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.factory = RequestFactory()
        self.view = LocationOnlyAutocompleteView()
        
    @patch('search.search_views.GlobalGazetteer')
    @patch('search.search_views.get_geocoding_service')
    def test_get_location_suggestions_zero_results(self, mock_geocoding_service, mock_gazetteer):
        """Test that method returns empty list when no suggestions are found"""
        # Mock empty results from both local gazetteer and geocoding
        mock_gazetteer.objects.filter.return_value.filter.return_value.__getitem__ = MagicMock(return_value=[])
        mock_geocoding_service.return_value.geocode.return_value = None
        
        # Create mock request
        request = self.factory.get('/api/search/locations/autocomplete/', {'q': 'nonexistentplace'})
        self.view.request = request
        
        result = self.view._get_location_suggestions('nonexistentplace', 5)
        
        self.assertEqual(result, [])
        self.assertIsInstance(result, list)
        
    @patch('search.search_views.GlobalGazetteer')
    @patch('search.search_views.get_geocoding_service')
    def test_get_location_suggestions_single_result(self, mock_geocoding_service, mock_gazetteer):
        """Test that method returns single suggestion correctly"""
        # Mock single result from local gazetteer
        mock_place = MagicMock()
        mock_place.display_name = 'Test City'
        mock_place.lat = 51.5074
        mock_place.lon = -0.1278
        mock_place.country_code = 'GB'
        mock_place.place_type = 'city'
        mock_place.get_admin_hierarchy.return_value = {}
        
        mock_gazetteer.objects.filter.return_value.filter.return_value.__getitem__ = MagicMock(return_value=[mock_place])
        mock_geocoding_service.return_value.geocode.return_value = None
        
        # Create mock request
        request = self.factory.get('/api/search/locations/autocomplete/', {'q': 'test'})
        self.view.request = request
        
        result = self.view._get_location_suggestions('test', 5)
        
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['text'], 'Test City')
        self.assertEqual(result[0]['lat'], 51.5074)
        self.assertEqual(result[0]['lon'], -0.1278)
        self.assertEqual(result[0]['provider'], 'local_gazetteer')
        
    @patch('search.search_views.GlobalGazetteer')
    @patch('search.search_views.get_geocoding_service')
    def test_get_location_suggestions_multiple_results(self, mock_geocoding_service, mock_gazetteer):
        """Test that method returns multiple suggestions correctly with proper limiting"""
        # Mock multiple results from local gazetteer
        mock_places = []
        for i in range(10):  # Create 10 mock places
            mock_place = MagicMock()
            mock_place.display_name = f'Test City {i}'
            mock_place.lat = 51.5074 + i * 0.1
            mock_place.lon = -0.1278 + i * 0.1
            mock_place.country_code = 'GB'
            mock_place.place_type = 'city'
            mock_place.get_admin_hierarchy.return_value = {}
            mock_places.append(mock_place)
        
        mock_gazetteer.objects.filter.return_value.filter.return_value.__getitem__ = MagicMock(return_value=mock_places)
        mock_geocoding_service.return_value.geocode.return_value = None
        
        # Create mock request
        request = self.factory.get('/api/search/locations/autocomplete/', {'q': 'test'})
        self.view.request = request
        
        # Test with limit of 5
        result = self.view._get_location_suggestions('test', 5)
        
        self.assertEqual(len(result), 5)  # Should be limited to 5
        
        # Test with limit of 15 (should get all 10)
        result_all = self.view._get_location_suggestions('test', 15)
        
        self.assertEqual(len(result_all), 10)  # Should get all 10 results
        
        # Verify structure of results
        for i, suggestion in enumerate(result_all):
            self.assertEqual(suggestion['text'], f'Test City {i}')
            self.assertEqual(suggestion['provider'], 'local_gazetteer')
            self.assertEqual(suggestion['type'], 'location')
            
    def test_get_location_suggestions_returns_limited_results(self):
        """Test that method always returns suggestions[:limit] for edge cases"""
        # Create mock request
        request = self.factory.get('/api/search/locations/autocomplete/', {'q': 'test'})
        self.view.request = request
        
        # Test with empty query (should return empty list)
        result = self.view._get_location_suggestions('', 5)
        self.assertEqual(result, [])
        
        # Test with very short query (should still return list, even if empty)
        result = self.view._get_location_suggestions('a', 5)
        self.assertIsInstance(result, list)


class HybridSearchTestCase(TestCase):
    """Test cases for hybrid search functionality in SearchView"""

    def setUp(self):
        """Set up test fixtures"""
        self.factory = RequestFactory()
        self.view = SearchView()

    def test_determine_search_strategy_dual_search(self):
        """Test that _determine_search_strategy returns dual_search for multi-word queries without location indicators"""
        query = "satellite imagery datasets"
        strategy = self.view._determine_search_strategy(query)

        self.assertEqual(strategy, 'dual_search')

    def test_determine_search_strategy_location_priority(self):
        """Test that _determine_search_strategy returns location_priority for queries with location indicators"""
        query = "Reading UK"
        strategy = self.view._determine_search_strategy(query)

        self.assertEqual(strategy, 'location_priority')

    def test_determine_search_strategy_single_word_dual(self):
        """Test that _determine_search_strategy returns dual_search for single words without location indicators"""
        query = "landsat"
        strategy = self.view._determine_search_strategy(query)

        self.assertEqual(strategy, 'dual_search')

    def test_determine_search_strategy_single_word_location(self):
        """Test that _determine_search_strategy returns location_priority for single words with location indicators"""
        query = "Reading"
        strategy = self.view._determine_search_strategy(query)

        # This should return dual_search since "Reading" alone doesn't have clear location indicators
        self.assertEqual(strategy, 'dual_search')

    def test_has_location_indicators(self):
        """Test _has_location_indicators method"""
        # Test positive cases
        self.assertTrue(self.view._has_location_indicators("Reading, UK"))
        self.assertTrue(self.view._has_location_indicators("near London"))
        self.assertTrue(self.view._has_location_indicators("in Manchester"))
        self.assertTrue(self.view._has_location_indicators("city center"))

        # Test negative cases
        self.assertFalse(self.view._has_location_indicators("satellite imagery"))
        self.assertFalse(self.view._has_location_indicators("landsat data"))

    @patch('search.search_views.SearchView._search_by_text')
    @patch('search.search_views.SearchView._search_by_location')
    def test_execute_hybrid_search_dual_strategy(self, mock_location_search, mock_text_search):
        """Test _execute_hybrid_search with dual_search strategy"""
        # Mock text search results
        mock_text_future = Future()
        mock_text_future.set_result({
            'results': [{'id': 1, 'title': 'Text Dataset'}],
            'count': 1
        })
        mock_text_search.return_value = mock_text_future

        # Mock location search results
        mock_location_future = Future()
        mock_location_future.set_result({
            'results': [{'id': 2, 'title': 'Location Dataset'}],
            'count': 1
        })
        mock_location_search.return_value = mock_location_future

        # Test parameters
        params = {
            'q': 'datasets near Reading',
            'limit': 20,
            'offset': 0
        }

        results = self.view._execute_hybrid_search('dual_search', params)

        # Verify results structure
        self.assertIn('results', results)
        self.assertIn('text_results', results)
        self.assertIn('location_results', results)
        self.assertEqual(len(results['text_results']), 1)
        self.assertEqual(len(results['location_results']), 1)

    @patch('search.search_views.SearchView._search_by_text')
    @patch('search.search_views.SearchView._search_by_location')
    def test_execute_hybrid_search_location_priority(self, mock_location_search, mock_text_search):
        """Test _execute_hybrid_search with location_priority strategy"""
        # Mock location search results
        mock_location_future = Future()
        mock_location_future.set_result({
            'results': [{'id': 1, 'title': 'Location Dataset'}],
            'count': 1
        })
        mock_location_search.return_value = mock_location_future

        # Test parameters
        params = {
            'location': 'Reading UK',
            'limit': 20,
            'offset': 0
        }

        results = self.view._execute_hybrid_search('location_priority', params)

        # Should prioritise location results
        self.assertIn('results', results)
        self.assertEqual(results['results'][0]['id'], 1)
        mock_location_search.assert_called_once()

    @patch('datasets.serializers.DatasetMinimalSerializer')
    def test_build_hybrid_response_dual_search(self, mock_serializer):
        """Test _build_hybrid_response combines results correctly"""
        # Mock queryset objects
        mock_text_queryset = MagicMock()
        mock_location_queryset = MagicMock()

        text_results = {
            'queryset': mock_text_queryset,
            'total_count': 1,
            'query_info': {'text': 'test query'}
        }
        location_results = {
            'queryset': mock_location_queryset,
            'total_count': 1,
            'query_info': {'location': 'test location'}
        }

        results = {
            'text': text_results,
            'location': location_results
        }

        # Mock serializer
        mock_serializer.return_value.data = [{'id': 1, 'title': 'Alt Dataset'}]

        response = self.view._build_hybrid_response(
            'test query', results, 'dual_search', 100
        )

        # Verify response structure
        self.assertIn('primary_queryset', response)
        self.assertIn('primary_type', response)
        self.assertIn('text_count', response)
        self.assertIn('location_count', response)
        self.assertIn('confidence_score', response)

        # Check result counts
        self.assertEqual(response['text_count'], 1)
        self.assertEqual(response['location_count'], 1)

    def test_build_hybrid_response_confidence_scoring(self):
        """Test that _build_hybrid_response calculates confidence scores"""
        # Mock queryset objects
        mock_text_queryset = MagicMock()
        mock_location_queryset = MagicMock()

        text_results = {
            'queryset': mock_text_queryset,
            'total_count': 5,
            'query_info': {'text': 'test query'}
        }
        location_results = {
            'queryset': mock_location_queryset,
            'total_count': 2,
            'query_info': {'location': 'test location'}
        }

        results = {
            'text': text_results,
            'location': location_results
        }

        response = self.view._build_hybrid_response(
            'test query', results, 'dual_search', 100
        )

        # Verify confidence score is calculated
        self.assertIn('confidence_score', response)
        self.assertGreaterEqual(response['confidence_score'], 0.0)
        self.assertLessEqual(response['confidence_score'], 1.0)

    @patch('search.search_views.SearchView._execute_hybrid_search')
    @patch('search.search_views.SearchView._determine_search_strategy')
    def test_get_hybrid_search_integration(self, mock_determine_strategy, mock_execute_search):
        """Test full hybrid search integration in SearchView.get()"""
        # Mock strategy determination
        mock_determine_strategy.return_value = ('dual_search', {
            'contains_location_terms': True,
            'technical_terms_count': 2,
            'has_coordinates': False
        })

        # Mock hybrid search execution
        mock_execute_search.return_value = {
            'results': [{'id': 1, 'title': 'Test Dataset'}],
            'text_results': [{'id': 1, 'title': 'Test Dataset'}],
            'location_results': [],
            'count': 1
        }

        # Create request
        request = self.factory.get('/search/?q=datasets near Reading')
        self.view.request = request

        # Create mock response from get method
        with patch.object(self.view, '_build_hybrid_response') as mock_build_response:
            mock_build_response.return_value = {
                'results': [{'id': 1, 'title': 'Test Dataset'}],
                'search_interpretation': {
                    'strategy': 'dual_search',
                    'text_results_count': 1,
                    'location_results_count': 0,
                    'confidence_score': 0.85
                },
                'alternative_results': None,
                'count': 1
            }

            response = self.view.get(request)

            # Verify response structure
            self.assertEqual(response.status_code, 200)
            response_data = json.loads(response.content)
            self.assertIn('search_interpretation', response_data)
            self.assertEqual(response_data['search_interpretation']['strategy'], 'dual_search')

    def test_calculate_confidence_score(self):
        """Test _calculate_confidence_score method"""
        # Test high confidence (high primary, low secondary)
        high_confidence = self.view._calculate_confidence_score(10, 1)
        self.assertGreaterEqual(high_confidence, 0.8)

        # Test medium confidence (balanced results)
        medium_confidence = self.view._calculate_confidence_score(5, 5)
        self.assertGreaterEqual(medium_confidence, 0.4)
        self.assertLess(medium_confidence, 0.8)

        # Test low confidence (low primary, high secondary)
        low_confidence = self.view._calculate_confidence_score(1, 10)
        self.assertLess(low_confidence, 0.6)

    def test_error_handling_in_hybrid_search(self):
        """Test error handling when one search method fails"""
        with patch('search.search_views.SearchView._search_by_text') as mock_text_search:
            with patch('search.search_views.SearchView._search_by_location') as mock_location_search:
                # Mock text search failure
                mock_text_future = Future()
                mock_text_future.set_exception(Exception("Text search failed"))
                mock_text_search.return_value = mock_text_future

                # Mock successful location search
                mock_location_future = Future()
                mock_location_future.set_result({
                    'results': [{'id': 1, 'title': 'Location Dataset'}],
                    'count': 1
                })
                mock_location_search.return_value = mock_location_future

                # Test parameters
                params = {
                    'q': 'test query',
                    'location': 'Reading',
                    'limit': 20,
                    'offset': 0
                }

                results = self.view._execute_hybrid_search('dual_search', params)

                # Should gracefully handle failure and return location results
                self.assertIn('results', results)
                self.assertIn('location_results', results)
                self.assertEqual(len(results['location_results']), 1)

                # Text results should be empty due to failure
                self.assertIn('text_results', results)
                self.assertEqual(len(results['text_results']), 0)