"""
Tests for LocationSearchService

Comprehensive test suite covering location resolution, spatial filtering,
and dataset search functionality with mock services for predictable testing.
"""

import pytest
from unittest.mock import patch, MagicMock
from django.test import TestCase, override_settings
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D

from ..services.location_search import LocationSearchService
from ..datasets_models import Dataset, GlobalGazetteer
from api.core.models import DataSource


class LocationSearchServiceTest(TestCase):
    """Test suite for LocationSearchService"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Create test data source
        self.data_source = DataSource.objects.create(
            name="Test Source",
            source_type="api"
        )
        
        # Create test datasets with different geographic coverages
        self.uk_dataset = Dataset.objects.create(
            title="UK Dataset",
            description="Dataset covering United Kingdom",
            data_source=self.data_source,
            external_id="uk_001",
            countries_covered=['GBR'],
            is_public=True,
            is_available=True,
            bbox_west=-8.0,
            bbox_south=49.0,
            bbox_east=2.0,
            bbox_north=61.0
        )
        
        self.france_dataset = Dataset.objects.create(
            title="France Dataset",
            description="Dataset covering France",
            data_source=self.data_source,
            external_id="fr_001",
            countries_covered=['FRA'],
            is_public=True,
            is_available=True,
            bbox_west=-5.0,
            bbox_south=42.0,
            bbox_east=8.0,
            bbox_north=51.0
        )
        
        self.global_dataset = Dataset.objects.create(
            title="Global Dataset",
            description="Global coverage dataset",
            data_source=self.data_source,
            external_id="global_001",
            countries_covered=['GBR', 'FRA', 'DEU', 'ESP'],
            is_public=True,
            is_available=True,
            bbox_west=-180.0,
            bbox_south=-90.0,
            bbox_east=180.0,
            bbox_north=90.0
        )
        
        # Create private dataset (should be excluded from searches)
        self.private_dataset = Dataset.objects.create(
            title="Private Dataset",
            description="Private dataset",
            data_source=self.data_source,
            external_id="private_001",
            countries_covered=['GBR'],
            is_public=False,
            is_available=True
        )
        
        # Initialize service
        self.service = LocationSearchService()
    
    def tearDown(self):
        """Clean up test data"""
        Dataset.objects.all().delete()
        DataSource.objects.all().delete()
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_resolve_place_success(self, mock_geocoding_class):
        """Test successful place resolution with valid location names"""
        # Mock geocoding service response
        mock_geocoding = MagicMock()
        mock_result = MagicMock()
        mock_result.lat = 51.5074
        mock_result.lon = -0.1278
        mock_result.display_name = "London, England, United Kingdom"
        mock_result.country_code = "GBR"
        mock_result.place_type = "city"
        mock_result.confidence_score = 0.9
        
        mock_geocoding.geocode.return_value = mock_result
        mock_geocoding_class.return_value = mock_geocoding
        
        # Test resolution
        result = self.service.resolve_place("London")\n        \n        # Verify result
        self.assertIsNotNone(result)
        self.assertEqual(result['lat'], 51.5074)
        self.assertEqual(result['lon'], -0.1278)
        self.assertEqual(result['display_name'], "London, England, United Kingdom")
        self.assertEqual(result['country_code'], "GBR")
        self.assertEqual(result['place_type'], "city")
        self.assertEqual(result['buffer_km'], 10)  # Default for cities
        
        # Verify service was called correctly
        mock_geocoding.geocode.assert_called_once_with("London", country_code=None)
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_resolve_place_with_country_filter(self, mock_geocoding_class):
        """Test place resolution with country_code parameter"""
        mock_geocoding = MagicMock()
        mock_result = MagicMock()
        mock_result.lat = 48.8566
        mock_result.lon = 2.3522
        mock_result.display_name = "Paris, France"
        mock_result.country_code = "FRA"
        mock_result.place_type = "city"
        mock_result.confidence_score = 0.95
        
        mock_geocoding.geocode.return_value = mock_result
        mock_geocoding_class.return_value = mock_geocoding
        
        result = self.service.resolve_place("Paris", country_code="FR")
        
        self.assertIsNotNone(result)
        self.assertEqual(result['country_code'], "FRA")
        mock_geocoding.geocode.assert_called_once_with("Paris", country_code="FR")
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_resolve_place_not_found(self, mock_geocoding_class):
        """Test handling of unknown location names"""
        mock_geocoding = MagicMock()
        mock_geocoding.geocode.return_value = None
        mock_geocoding_class.return_value = mock_geocoding
        
        result = self.service.resolve_place("NonexistentPlace")
        
        self.assertIsNone(result)
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_resolve_place_low_confidence(self, mock_geocoding_class):
        """Test handling of low confidence geocoding results"""
        mock_geocoding = MagicMock()
        mock_result = MagicMock()
        mock_result.confidence_score = 0.3  # Below threshold
        mock_geocoding.geocode.return_value = mock_result
        mock_geocoding_class.return_value = mock_geocoding
        
        result = self.service.resolve_place("AmbiguousPlace")
        
        self.assertIsNone(result)
    
    @patch('datasets.services.location_search.GlobalCountryDetectionService')
    def test_resolve_country_by_code(self, mock_country_service_class):
        """Test country resolution using ISO codes"""
        mock_country_service = MagicMock()
        mock_country_service.get_country_info.return_value = {
            'iso3': 'GBR',
            'name': 'United Kingdom'
        }
        mock_country_service_class.return_value = mock_country_service
        
        result = self.service.resolve_country("GB")
        
        self.assertEqual(result, "GBR")
        mock_country_service.get_country_info.assert_called_once_with("GB")
    
    @patch('datasets.services.location_search.GlobalCountryDetectionService')
    def test_resolve_country_by_name(self, mock_country_service_class):
        """Test country resolution using country names"""
        mock_country_service = MagicMock()
        mock_country_service.get_country_info.return_value = {
            'iso3': 'FRA',
            'name': 'France'
        }
        mock_country_service_class.return_value = mock_country_service
        
        result = self.service.resolve_country("France")
        
        self.assertEqual(result, "FRA")
    
    @patch('datasets.services.location_search.GlobalGazetteer.objects')
    def test_get_location_suggestions(self, mock_gazetteer_objects):
        """Test autocomplete suggestions functionality"""
        # Mock gazetteer suggestions
        mock_suggestion1 = MagicMock()
        mock_suggestion1.name = "London"
        mock_suggestion1.display_name = "London, England, UK"
        mock_suggestion1.country_code = "GBR"
        mock_suggestion1.place_type = "city"
        mock_suggestion1.latitude = 51.5074
        mock_suggestion1.longitude = -0.1278
        
        mock_suggestion2 = MagicMock()
        mock_suggestion2.name = "Londonderry"
        mock_suggestion2.display_name = "Londonderry, Northern Ireland, UK"
        mock_suggestion2.country_code = "GBR"
        mock_suggestion2.place_type = "city"
        mock_suggestion2.latitude = 54.9966
        mock_suggestion2.longitude = -7.3086
        
        mock_gazetteer_objects.fast_geocode.return_value = [mock_suggestion1, mock_suggestion2]
        
        results = self.service.get_location_suggestions("Lon", limit=5)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]['name'], "London")
        self.assertEqual(results[0]['country_code'], "GBR")
        self.assertEqual(results[1]['name'], "Londonderry")
        
        mock_gazetteer_objects.fast_geocode.assert_called_once_with("Lon", max_results=5)
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_search_datasets_by_place(self, mock_geocoding_class):
        """Test location-based dataset search with various places"""
        # Mock successful geocoding
        mock_geocoding = MagicMock()
        mock_result = MagicMock()
        mock_result.lat = 51.5074
        mock_result.lon = -0.1278
        mock_result.display_name = "London, UK"
        mock_result.country_code = "GBR"
        mock_result.place_type = "city"
        mock_result.confidence_score = 0.9
        
        mock_geocoding.geocode.return_value = mock_result
        mock_geocoding_class.return_value = mock_geocoding
        
        # Mock spatial filtering (since we can't easily test actual PostGIS in unit tests)
        with patch.object(self.service, '_apply_buffer_to_queryset') as mock_filter:
            expected_queryset = Dataset.objects.filter(is_public=True, is_available=True)\n            mock_filter.return_value = expected_queryset
            \n            queryset = self.service.search_datasets_by_place("London")\n            \n            # Verify the method was called with correct parameters\n            mock_filter.assert_called_once()\n            args = mock_filter.call_args[0]\n            # Check base queryset filtering\n            self.assertEqual(str(args[0].query), str(expected_queryset.query))\n            # Check point creation\n            self.assertIsInstance(args[1], Point)\n            # Check default buffer for city\n            self.assertEqual(args[2], 10)
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_search_datasets_by_place_with_radius(self, mock_geocoding_class):
        """Test custom radius parameter"""
        mock_geocoding = MagicMock()
        mock_result = MagicMock()
        mock_result.lat = 51.5074
        mock_result.lon = -0.1278
        mock_result.confidence_score = 0.9
        mock_geocoding.geocode.return_value = mock_result
        mock_geocoding_class.return_value = mock_geocoding
        
        with patch.object(self.service, '_apply_buffer_to_queryset') as mock_filter:
            mock_filter.return_value = Dataset.objects.none()
            
            self.service.search_datasets_by_place("London", radius_km=25)
            
            # Verify custom radius was used
            args = mock_filter.call_args[0]
            self.assertEqual(args[2], 25)
    
    def test_search_datasets_by_country(self):
        """Test country-based dataset filtering"""
        with patch.object(self.service, 'resolve_country') as mock_resolve:
            mock_resolve.return_value = "GBR"
            
            queryset = self.service.search_datasets_by_country("UK")
            
            # Should find UK datasets
            results = list(queryset)
            self.assertEqual(len(results), 2)  # uk_dataset and global_dataset
            self.assertIn(self.uk_dataset, results)
            self.assertIn(self.global_dataset, results)
            self.assertNotIn(self.france_dataset, results)
            self.assertNotIn(self.private_dataset, results)
    
    def test_search_datasets_by_bbox(self):
        """Test bounding box search functionality"""
        # Test with bbox around UK
        west, south, east, north = -8.0, 49.0, 2.0, 61.0
        
        with patch('datasets.services.location_search.connection') as mock_connection:
            mock_cursor = MagicMock()
            mock_cursor.fetchone.return_value = ('bbox_geom',)  # Has bbox_geom column
            mock_connection.cursor.return_value = mock_cursor
            
            with patch.object(Dataset.objects, 'extra') as mock_extra:
                expected_queryset = Dataset.objects.filter(is_public=True, is_available=True)
                mock_extra.return_value = expected_queryset
                
                queryset = self.service.search_datasets_by_bbox(west, south, east, north)
                
                # Verify spatial query was constructed
                mock_extra.assert_called_once()
                args, kwargs = mock_extra.call_args
                self.assertIn('bbox_geom', kwargs['where'][0])
    
    def test_empty_results_handling(self):
        """Test behavior when no datasets match location criteria"""
        with patch.object(self.service, 'resolve_place') as mock_resolve:
            mock_resolve.return_value = None
            
            queryset = self.service.search_datasets_by_place("NonexistentPlace")
            
            self.assertEqual(queryset.count(), 0)
    
    def test_spatial_point_creation(self):
        """Test Point geometry creation from coordinates"""
        lat, lon = 51.5074, -0.1278
        point = self.service._create_spatial_point(lat, lon)
        
        self.assertIsInstance(point, Point)
        self.assertEqual(point.x, lon)  # PostGIS uses lon,lat order
        self.assertEqual(point.y, lat)
        self.assertEqual(point.srid, 4326)
    
    def test_coordinate_validation(self):
        """Test coordinate range validation"""
        # Valid coordinates
        self.assertTrue(self.service._validate_coordinates(51.5, -0.1))
        self.assertTrue(self.service._validate_coordinates(-90, 180))
        self.assertTrue(self.service._validate_coordinates(90, -180))
        
        # Invalid coordinates
        self.assertFalse(self.service._validate_coordinates(91, 0))  # Lat > 90
        self.assertFalse(self.service._validate_coordinates(-91, 0))  # Lat < -90
        self.assertFalse(self.service._validate_coordinates(0, 181))  # Lon > 180
        self.assertFalse(self.service._validate_coordinates(0, -181))  # Lon < -180
        
        # Non-numeric coordinates
        self.assertFalse(self.service._validate_coordinates("invalid", 0))
        self.assertFalse(self.service._validate_coordinates(0, "invalid"))
    
    def test_get_default_buffer(self):
        """Test buffer distance based on place type"""
        self.assertEqual(self.service._get_default_buffer("city"), 10)
        self.assertEqual(self.service._get_default_buffer("town"), 5)
        self.assertEqual(self.service._get_default_buffer("village"), 2)
        self.assertEqual(self.service._get_default_buffer("country"), 50)
        self.assertEqual(self.service._get_default_buffer("region"), 25)
        self.assertEqual(self.service._get_default_buffer("unknown"), 10)  # Default
    
    @patch('datasets.services.location_search.GlobalGeocodingService')
    def test_geocoding_service_failure(self, mock_geocoding_class):
        """Test behavior when geocoding service fails"""
        mock_geocoding = MagicMock()
        mock_geocoding.geocode.side_effect = Exception("Service unavailable")
        mock_geocoding_class.return_value = mock_geocoding
        
        result = self.service.resolve_place("London")
        
        self.assertIsNone(result)
    
    def test_empty_query_handling(self):
        """Test behavior with empty or None queries"""
        self.assertIsNone(self.service.resolve_place(""))
        self.assertIsNone(self.service.resolve_place(None))
        self.assertIsNone(self.service.resolve_place("   "))
        
        self.assertIsNone(self.service.resolve_country(""))
        self.assertIsNone(self.service.resolve_country(None))
        
        self.assertEqual(self.service.get_location_suggestions(""), [])
        self.assertEqual(self.service.get_location_suggestions("a"), [])  # Too short
    
    def test_service_initialization(self):
        """Test service initialization with different configurations"""
        custom_service = LocationSearchService(
            default_buffer_km=20,
            max_results=500,
            confidence_threshold=0.7
        )
        
        self.assertEqual(custom_service.default_buffer_km, 20)
        self.assertEqual(custom_service.max_results, 500)
        self.assertEqual(custom_service.confidence_threshold, 0.7)
    
    def test_multiple_country_filtering(self):
        """Test filtering by multiple countries simultaneously"""
        # This would test the array overlap functionality
        with patch.object(self.service, 'resolve_country') as mock_resolve:
            mock_resolve.side_effect = lambda x: {'GBR': 'GBR', 'FRA': 'FRA'}.get(x)
            
            # Test that global dataset appears in both UK and France searches
            uk_queryset = self.service.search_datasets_by_country("GBR")
            france_queryset = self.service.search_datasets_by_country("FRA")
            
            uk_results = list(uk_queryset)
            france_results = list(france_queryset)
            
            # Global dataset should appear in both
            self.assertIn(self.global_dataset, uk_results)
            self.assertIn(self.global_dataset, france_results)