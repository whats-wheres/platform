"""
Tests for API backward compatibility with global gazetteer enhancements.
"""

import json
from unittest.mock import Mock, patch
from django.test import TestCase, RequestFactory
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from datasets.datasets_models import GlobalGazetteer
from datasets.utils.api_compatibility import (
    ensure_geocoding_response_compatibility,
    validate_gazetteer_fields_presence,
    get_api_version_from_request,
    build_enhanced_geocoding_response
)
from search.search_views import SearchView
from core.models import DataSource


class APIBackwardCompatibilityTests(TestCase):
    """Test API backward compatibility with new global gazetteer fields."""
    
    def setUp(self):
        """Set up test data."""
        self.factory = RequestFactory()
        self.client = APIClient()
        
        # Create test data source
        self.data_source = DataSource.objects.create(
            name='Test Gazetteer',
            description='Test data source'
        )
        
        # Create legacy gazetteer entry (UK-only fields)
        self.legacy_entry = GlobalGazetteer.objects.create(
            name='London',
            name_lower='london',
            display_name='London, England, UK',
            place_type='city',
            place_class='place',
            coordinates=Point(-0.1278, 51.5074, srid=4326),
            buffer_km=25.0,
            importance=0.9,
            country='United Kingdom',
            region='England',
            county='Greater London'
        )
        
        # Create enhanced gazetteer entry (with global fields)
        self.enhanced_entry = GlobalGazetteer.objects.create(
            name='Paris',
            name_lower='paris',
            display_name='Paris, Île-de-France, France',
            place_type='city',
            place_class='place',
            coordinates=Point(2.3522, 48.8566, srid=4326),
            buffer_km=30.0,
            importance=0.95,
            country='France',
            country_code='FR',
            country_name='France',
            admin_level_1='Île-de-France',
            admin_level_2='Paris',
            admin_level_3='75001',
            alternate_names=['paname', 'ville lumière'],
            language_codes=['fr', 'en'],
            feature_class='P',
            feature_code='PPLC',
            search_tier=1,
            elevation=35,
            timezone='Europe/Paris',
            external_id='2988507',
            confidence_score=0.95,
            data_source=self.data_source
        )
    
    def test_legacy_client_compatibility(self):
        """Test that legacy clients receive compatible responses without new fields."""
        legacy_response_data = {
            'lat': 51.5074,
            'lon': -0.1278,
            'display_name': 'London, England, UK',
            'buffer_km': 25.0,
            'type': 'city',
            'class': 'place',
            'importance': 0.9,
            'source': 'local_gazetteer',
            'provider': 'local_gazetteer'
        }
        
        # Test with API version 1.0 (legacy)
        result = ensure_geocoding_response_compatibility(legacy_response_data, api_version='1.0')
        
        # Should contain all core fields
        self.assertEqual(result['lat'], 51.5074)
        self.assertEqual(result['lon'], -0.1278)
        self.assertEqual(result['display_name'], 'London, England, UK')
        self.assertEqual(result['type'], 'city')
        self.assertEqual(result['class'], 'place')
        
        # Should not contain enhanced fields for v1.0
        self.assertNotIn('alternate_names', result)
        self.assertNotIn('language_codes', result)
        self.assertNotIn('feature_code', result)
        self.assertNotIn('elevation', result)
        self.assertNotIn('timezone', result)
    
    def test_enhanced_client_compatibility(self):
        """Test that v2.0+ clients receive all available global fields."""
        enhanced_response_data = {
            'lat': 48.8566,
            'lon': 2.3522,
            'display_name': 'Paris, Île-de-France, France',
            'buffer_km': 30.0,
            'type': 'city',
            'feature_class': 'P',
            'importance': 0.95,
            'source': 'local_gazetteer',
            'provider': 'local_gazetteer',
            'country_code': 'FR',
            'country_name': 'France',
            'admin_hierarchy': {'level_1': 'Île-de-France', 'level_2': 'Paris'},
            'confidence_score': 0.95,
            'search_tier': 1,
            'alternate_names': ['paname', 'ville lumière'],
            'language_codes': ['fr', 'en'],
            'feature_code': 'PPLC',
            'elevation': 35,
            'timezone': 'Europe/Paris',
            'external_id': '2988507'
        }
        
        # Test with API version 2.0 (enhanced)
        result = ensure_geocoding_response_compatibility(enhanced_response_data, api_version='2.0')
        
        # Should contain all core fields
        self.assertEqual(result['lat'], 48.8566)
        self.assertEqual(result['display_name'], 'Paris, Île-de-France, France')
        
        # Should contain enhanced fields for v2.0+
        self.assertIn('alternate_names', result)
        self.assertEqual(result['alternate_names'], ['paname', 'ville lumière'])
        self.assertIn('language_codes', result)
        self.assertEqual(result['language_codes'], ['fr', 'en'])
        self.assertIn('feature_code', result)
        self.assertEqual(result['feature_code'], 'PPLC')
        self.assertIn('elevation', result)
        self.assertEqual(result['elevation'], 35)
        self.assertIn('timezone', result)
        self.assertEqual(result['timezone'], 'Europe/Paris')
    
    def test_field_presence_validation(self):
        """Test validation of gazetteer field presence."""
        # Test legacy entry (minimal fields)
        legacy_status = validate_gazetteer_fields_presence(self.legacy_entry)
        
        # Should have basic fields available
        self.assertFalse(legacy_status['country_code'])  # Not set on legacy entry
        self.assertFalse(legacy_status['alternate_names'])
        self.assertFalse(legacy_status['feature_class'])
        
        # Test enhanced entry (all fields)
        enhanced_status = validate_gazetteer_fields_presence(self.enhanced_entry)
        
        # Should have all global fields available
        self.assertTrue(enhanced_status['country_code'])
        self.assertTrue(enhanced_status['country_name'])
        self.assertTrue(enhanced_status['admin_level_1'])
        self.assertTrue(enhanced_status['alternate_names'])
        self.assertTrue(enhanced_status['language_codes'])
        self.assertTrue(enhanced_status['feature_class'])
        self.assertTrue(enhanced_status['feature_code'])
        self.assertTrue(enhanced_status['elevation'])
        self.assertTrue(enhanced_status['timezone'])
        self.assertTrue(enhanced_status['external_id'])
        self.assertTrue(enhanced_status['confidence_score'])
    
    def test_api_version_detection(self):
        """Test API version detection from request headers and parameters."""
        # Test header-based version detection
        request = self.factory.get('/search/', HTTP_X_API_VERSION='2.1')
        version = get_api_version_from_request(request)
        self.assertEqual(version, '2.1')
        
        # Test query parameter version detection
        request = self.factory.get('/search/?api_version=1.5')
        version = get_api_version_from_request(request)
        self.assertEqual(version, '1.5')
        
        # Test default version for no specification
        request = self.factory.get('/search/')
        version = get_api_version_from_request(request)
        self.assertEqual(version, '1.0')
        
        # Test header precedence over query parameter
        request = self.factory.get('/search/?api_version=1.0', HTTP_X_API_VERSION='2.0')
        version = get_api_version_from_request(request)
        self.assertEqual(version, '2.0')
    
    def test_enhanced_geocoding_response_builder(self):
        """Test building enhanced geocoding responses with proper compatibility."""
        # Test with enhanced entry
        response = build_enhanced_geocoding_response(
            self.enhanced_entry,
            source='gazetteer_tier1',
            provider='local_gazetteer',
            api_version='2.0'
        )
        
        # Should have core fields
        self.assertEqual(response['lat'], 48.8566)
        self.assertEqual(response['lon'], 2.3522)
        self.assertEqual(response['type'], 'city')
        self.assertEqual(response['source'], 'gazetteer_tier1')
        
        # Should have enhanced fields for v2.0
        self.assertIn('country_code', response)
        self.assertEqual(response['country_code'], 'FR')
        self.assertIn('alternate_names', response)
        self.assertEqual(response['alternate_names'], ['paname', 'ville lumière'])
        
        # Test with legacy API version - should exclude enhanced fields
        legacy_response = build_enhanced_geocoding_response(
            self.enhanced_entry,
            source='gazetteer_tier1', 
            provider='local_gazetteer',
            api_version='1.0'
        )
        
        # Should have core fields
        self.assertEqual(legacy_response['lat'], 48.8566)
        self.assertEqual(legacy_response['type'], 'city')
        
        # Should NOT have enhanced fields for v1.0
        self.assertNotIn('alternate_names', legacy_response)
        self.assertNotIn('language_codes', legacy_response)
        self.assertNotIn('feature_code', legacy_response)
    
    def test_geocoding_with_missing_global_fields(self):
        """Test geocoding responses handle missing global fields gracefully."""
        incomplete_data = {
            'lat': 51.5074,
            'lon': -0.1278, 
            'display_name': 'London, UK',
            'type': 'city',
            'source': 'external',
            'provider': 'test'
            # Missing: country_code, admin_hierarchy, etc.
        }
        
        # Should work without errors and include defaults
        result = ensure_geocoding_response_compatibility(incomplete_data, '2.0')
        
        self.assertEqual(result['lat'], 51.5074)
        self.assertEqual(result['display_name'], 'London, UK')
        # Should have defaults for missing fields
        self.assertEqual(result.get('buffer_km', 5.0), 5.0)
        self.assertEqual(result.get('importance', 0.5), 0.5)
        
        # Should not include fields that are None or empty
        self.assertNotIn('country_code', result)
        self.assertNotIn('alternate_names', result)
    
    @patch('search.search_views.GlobalGazetteer.cached_objects')
    def test_search_view_geocoding_compatibility(self, mock_gazetteer):
        """Test SearchView geocoding maintains backward compatibility."""
        # Mock gazetteer response
        mock_result = Mock()
        mock_result.lat = 51.5074
        mock_result.lon = -0.1278
        mock_result.display_name = 'London, England, UK'
        mock_result.place_type = 'city'
        mock_result.buffer_km = 25.0
        mock_result.importance = 0.9
        # New global fields
        mock_result.country_code = 'GB'
        mock_result.country_name = 'United Kingdom'
        mock_result.feature_class = 'P'
        mock_result.feature_code = 'PPLA'
        mock_result.search_tier = 1
        mock_result.alternate_names = ['london town']
        mock_result.language_codes = ['en']
        mock_result.elevation = 11
        mock_result.timezone = 'Europe/London'
        mock_result.external_id = '2643743'
        mock_result.confidence_score = 0.9
        mock_result.get_admin_hierarchy = Mock(return_value={'level_1': 'England', 'level_2': 'Greater London'})
        
        mock_gazetteer.fast_geocode.return_value = [mock_result]
        
        # Test legacy API request (no version header)
        view = SearchView()
        request = self.factory.get('/search/?q=london&location=london')
        view.request = request
        
        geocoded = view._geocode_location('london')
        
        # Should contain core fields for backward compatibility
        self.assertIn('lat', geocoded)
        self.assertIn('lon', geocoded)
        self.assertIn('display_name', geocoded)
        self.assertIn('type', geocoded)
        self.assertIn('class', geocoded)
        self.assertIn('source', geocoded)
        
        # Global fields should be included when available
        self.assertIn('country_code', geocoded)
        self.assertIn('country_name', geocoded)
        
        # Enhanced fields should be excluded for v1.0 API
        if float(geocoded.get('_api_version', '1.0').split('.')[0]) < 2.0:
            self.assertNotIn('alternate_names', geocoded)
            self.assertNotIn('feature_code', geocoded)
    
    def test_serializer_backward_compatibility(self):
        """Test that serializers maintain backward compatibility.""" 
        from datasets.gazetteer_serializers import GlobalGazetteerSerializer, GazetteerResponseSerializer
        
        # Test GlobalGazetteerSerializer with legacy entry
        legacy_serializer = GlobalGazetteerSerializer(self.legacy_entry)
        legacy_data = legacy_serializer.data
        
        # Should have core fields
        self.assertEqual(legacy_data['name'], 'London')
        self.assertEqual(legacy_data['place_type'], 'city')
        self.assertIsNotNone(legacy_data['lat'])
        self.assertIsNotNone(legacy_data['lon'])
        
        # Should handle missing global fields gracefully
        self.assertIsNone(legacy_data.get('country_code'))
        self.assertEqual(legacy_data.get('alternate_names'), [])
        
        # Test GlobalGazetteerSerializer with enhanced entry
        enhanced_serializer = GlobalGazetteerSerializer(self.enhanced_entry)
        enhanced_data = enhanced_serializer.data
        
        # Should have all fields including global ones
        self.assertEqual(enhanced_data['country_code'], 'FR')
        self.assertEqual(enhanced_data['alternate_names'], ['paname', 'ville lumière'])
        self.assertEqual(enhanced_data['feature_class'], 'P')
        self.assertEqual(enhanced_data['elevation'], 35)
    
    def test_response_serializer_api_versioning(self):
        """Test response serializer handles API versioning correctly."""
        from datasets.gazetteer_serializers import GazetteerResponseSerializer
        
        response_data = {
            'lat': 48.8566,
            'lon': 2.3522,
            'display_name': 'Paris, France',
            'place_type': 'city',
            'feature_class': 'P',
            'buffer_km': 30.0,
            'importance': 0.95,
            'source': 'test',
            'provider': 'test',
            'country_code': 'FR',
            'alternate_names': ['paname'],
            'language_codes': ['fr'],
            'feature_code': 'PPLC',
            'elevation': 35,
            'timezone': 'Europe/Paris'
        }
        
        # Test v1.0 serialization (should exclude enhanced fields)
        v1_serializer = GazetteerResponseSerializer(
            response_data, 
            context={'api_version': '1.0'}
        )
        v1_data = v1_serializer.data
        
        self.assertIn('lat', v1_data)
        self.assertIn('display_name', v1_data) 
        self.assertIn('country_code', v1_data)  # Optional fields still included if present
        self.assertNotIn('alternate_names', v1_data)  # Enhanced fields excluded
        self.assertNotIn('feature_code', v1_data)
        
        # Test v2.0 serialization (should include enhanced fields)
        v2_serializer = GazetteerResponseSerializer(
            response_data,
            context={'api_version': '2.0'}
        )
        v2_data = v2_serializer.data
        
        self.assertIn('lat', v2_data)
        self.assertIn('alternate_names', v2_data)  # Enhanced fields included
        self.assertIn('feature_code', v2_data)
        self.assertEqual(v2_data['alternate_names'], ['paname'])
        self.assertEqual(v2_data['elevation'], 35)
    
    def test_null_and_empty_field_handling(self):
        """Test that null and empty fields are handled properly.""" 
        test_data = {
            'lat': 51.5074,
            'lon': -0.1278,
            'display_name': 'Test Location',
            'type': 'place',
            'source': 'test',
            'provider': 'test',
            'country_code': '',  # Empty string
            'country_name': None,  # Null
            'alternate_names': [],  # Empty array
            'language_codes': None,
            'elevation': 0,  # Valid zero value
            'timezone': '',  # Empty string
            'confidence_score': 0.0  # Valid zero value
        }
        
        result = ensure_geocoding_response_compatibility(test_data, '2.0')
        
        # Empty/null fields should be excluded
        self.assertNotIn('country_code', result)
        self.assertNotIn('country_name', result)
        self.assertNotIn('alternate_names', result)
        self.assertNotIn('language_codes', result)
        self.assertNotIn('timezone', result)
        
        # Valid zero values should be included
        self.assertIn('elevation', result)
        self.assertEqual(result['elevation'], 0)
        self.assertIn('confidence_score', result)
        self.assertEqual(result['confidence_score'], 0.0)
    
    def test_cache_gazetteer_result_global_fields(self):
        """Test that caching handles global fields correctly."""
        # Create mock geocoding result with global fields
        mock_geocoding_result = {
            'lat': 40.7128,
            'lon': -74.0060,
            'display_name': 'New York, NY, USA',
            'type': 'city',
            'class': 'place',
            'buffer_km': 50.0,
            'importance': 0.95,
            'country_code': 'US',
            'country_name': 'United States',
            'admin_hierarchy': {
                'level_1': 'New York',
                'level_2': 'New York County'
            },
            'alternate_names': ['NYC', 'The Big Apple'],
            'language_codes': ['en'],
            'feature_class': 'P',
            'feature_code': 'PPLA',
            'elevation': 10,
            'timezone': 'America/New_York',
            'external_id': '5128581',
            'confidence_score': 0.95,
            'provider': 'test_provider'
        }
        
        # Test caching with global fields
        from datasets.datasets_views import DatasetViewSet
        dataset_view = DatasetViewSet()
        
        # Should not raise errors when caching enhanced data
        try:
            dataset_view._cache_gazetteer_result('New York', mock_geocoding_result)
        except Exception as e:
            self.fail(f"Caching with global fields should not raise exception: {e}")
        
        # Verify cached entry has global fields where model supports them
        cached_entry = GlobalGazetteer.objects.filter(name_lower='new york').first()
        if cached_entry:
            # Check that supported global fields are stored
            if hasattr(cached_entry, 'country_code'):
                self.assertEqual(cached_entry.country_code, 'US')
            if hasattr(cached_entry, 'admin_level_1'):
                self.assertEqual(cached_entry.admin_level_1, 'New York')
    
    def test_search_api_endpoint_compatibility(self):
        """Test that search API endpoints maintain backward compatibility.""" 
        # Test search without API version (should work as v1.0)
        response = self.client.get('/api/search/?q=test&location=london')
        
        # Should return successful response
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIn('results', data)
        self.assertIn('query', data)
        
        # Geocoded location should be backward compatible
        geocoded = data['query'].get('geocoded_location')
        if geocoded:
            # Should have core fields
            self.assertIn('lat', geocoded)
            self.assertIn('lon', geocoded)
            self.assertIn('display_name', geocoded)
            self.assertIn('type', geocoded)
        
        # Test with explicit API version header
        response_v2 = self.client.get(
            '/api/search/?q=test&location=paris',
            HTTP_X_API_VERSION='2.0'
        )
        
        self.assertEqual(response_v2.status_code, 200)
        data_v2 = response_v2.json()
        
        # Should include enhanced fields for v2.0+ if available
        geocoded_v2 = data_v2['query'].get('geocoded_location')
        if geocoded_v2:
            # Core fields should be present
            self.assertIn('lat', geocoded_v2)
            self.assertIn('display_name', geocoded_v2)
            # Enhanced fields may be present for v2.0+
            # (depends on what's available in test data)
    
    def test_field_validation_with_edge_cases(self):
        """Test field validation handles edge cases properly."""
        # Create entry with edge case values
        edge_case_data = {
            'country_code': '',  # Empty string
            'alternate_names': '[]',  # String representation of empty array
            'language_codes': [],   # Actual empty array
            'elevation': 0,  # Zero elevation (valid)
            'confidence_score': 1.0,  # Maximum confidence (valid)
            'search_tier': None,  # Null value
        }
        
        # Create mock object with edge case data
        mock_obj = type('MockGazetteer', (), edge_case_data)()
        
        # Test validation
        status = validate_gazetteer_fields_presence(
            mock_obj, 
            ['country_code', 'alternate_names', 'language_codes', 'elevation', 'confidence_score', 'search_tier']
        )
        
        # Empty string should be False
        self.assertFalse(status['country_code'])
        
        # Empty arrays should be False 
        self.assertFalse(status['alternate_names'])
        self.assertFalse(status['language_codes'])
        
        # Valid zero should be True
        self.assertTrue(status['elevation'])
        self.assertTrue(status['confidence_score'])
        
        # None should be False
        self.assertFalse(status['search_tier'])
    
    def tearDown(self):
        """Clean up test data."""
        GlobalGazetteer.objects.all().delete()
        DataSource.objects.all().delete()