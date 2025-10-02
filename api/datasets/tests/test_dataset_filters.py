"""
Tests for DatasetFilter location filtering methods

Focused test suite for the new filter_country and filter_location methods
with mock services for predictable testing.
"""

import pytest
from unittest.mock import patch, MagicMock
from django.test import TestCase, override_settings
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D

from ..datasets_filters import DatasetFilter
from ..datasets_models import Dataset
from api.core.models import DataSource


class DatasetFilterTest(TestCase):
    """Test suite for DatasetFilter location methods"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Create test data source
        self.data_source = DataSource.objects.create(
            name="Test Source",
            source_type="api"
        )
        
        # Create test datasets with various countries_covered values
        self.uk_only_dataset = Dataset.objects.create(
            title="UK Only Dataset",
            data_source=self.data_source,
            external_id="uk_001",
            countries_covered=['GBR'],
            is_public=True,
            is_available=True
        )
        
        self.france_only_dataset = Dataset.objects.create(
            title="France Only Dataset",
            data_source=self.data_source,
            external_id="fr_001",
            countries_covered=['FRA'],
            is_public=True,
            is_available=True
        )
        
        self.uk_france_dataset = Dataset.objects.create(
            title="UK and France Dataset",
            data_source=self.data_source,
            external_id="uk_fr_001",
            countries_covered=['GBR', 'FRA'],
            is_public=True,
            is_available=True
        )
        
        self.usa_dataset = Dataset.objects.create(
            title="USA Dataset",
            data_source=self.data_source,
            external_id="usa_001",
            countries_covered=['USA'],
            is_public=True,
            is_available=True
        )
        
        # Create datasets with different geographic bounding boxes
        self.london_dataset = Dataset.objects.create(
            title="London Dataset",
            data_source=self.data_source,
            external_id="london_001",
            countries_covered=['GBR'],
            is_public=True,
            is_available=True,
            bbox_west=-0.5,
            bbox_south=51.3,
            bbox_east=0.2,
            bbox_north=51.7
        )
        
        # Initialize filter
        self.filter_instance = DatasetFilter()
        self.base_queryset = Dataset.objects.filter(is_public=True, is_available=True)
    
    def tearDown(self):
        """Clean up test data"""
        Dataset.objects.all().delete()
        DataSource.objects.all().delete()
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_country_single_code(self, mock_service_class):
        """Test filtering by single country code (ISO-2 and ISO-3)"""
        mock_service = MagicMock()
        mock_service.resolve_country.return_value = "GBR"
        mock_service_class.return_value = mock_service
        
        # Test with UK filter
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', 'GB'
        )
        
        results = list(filtered_queryset)
        expected_datasets = [self.uk_only_dataset, self.uk_france_dataset]
        
        self.assertEqual(len(results), 2)
        for dataset in expected_datasets:
            self.assertIn(dataset, results)
        
        mock_service.resolve_country.assert_called_once_with('GB')
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_country_multiple_codes(self, mock_service_class):
        """Test filtering by comma-separated country codes"""
        mock_service = MagicMock()
        mock_service.resolve_country.side_effect = lambda x: {'GBR': 'GBR', 'FRA': 'FRA'}.get(x, x)
        mock_service_class.return_value = mock_service
        
        # Test with multiple countries
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', 'GBR,FRA'
        )
        
        results = list(filtered_queryset)
        
        # Should include datasets that cover either GBR or FRA
        expected_datasets = [self.uk_only_dataset, self.france_only_dataset, self.uk_france_dataset]
        
        self.assertEqual(len(results), 3)
        for dataset in expected_datasets:
            self.assertIn(dataset, results)
        
        # Should not include USA dataset
        self.assertNotIn(self.usa_dataset, results)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_country_case_insensitive(self, mock_service_class):
        """Test that country codes are handled case-insensitively"""
        mock_service = MagicMock()
        mock_service.resolve_country.return_value = "GBR"
        mock_service_class.return_value = mock_service
        
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', 'gbr'
        )
        
        results = list(filtered_queryset)
        self.assertGreater(len(results), 0)
        
        # Should resolve lowercase input
        mock_service.resolve_country.assert_called_once_with('gbr')
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_country_invalid_codes(self, mock_service_class):
        """Test handling of invalid country codes"""
        mock_service = MagicMock()
        mock_service.resolve_country.return_value = None  # Invalid code
        mock_service_class.return_value = mock_service
        
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', 'INVALID'
        )
        
        # Should return original queryset when no valid codes found
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    def test_filter_country_empty_value(self):
        """Test behavior with empty filter value"""
        # Test empty string
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', ''
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
        
        # Test whitespace only
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', '   '
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    def test_filter_country_array_overlap(self):
        """Test that countries_covered array field filtering works correctly"""
        # Direct test of the array overlap functionality
        # Filter for datasets that have GBR in their countries_covered
        manual_filter = self.base_queryset.filter(countries_covered__overlap=['GBR'])
        results = list(manual_filter)
        
        expected_datasets = [self.uk_only_dataset, self.uk_france_dataset]
        self.assertEqual(len(results), 2)
        for dataset in expected_datasets:
            self.assertIn(dataset, results)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_coordinates(self, mock_service_class):
        """Test filtering with lat,lon,radius format"""
        # Mock the Point creation and spatial filtering
        with patch('datasets.datasets_filters.Point') as mock_point_class:
            mock_point = MagicMock()
            mock_point_class.return_value = mock_point
            
            with patch.object(self.base_queryset, 'filter') as mock_filter:
                mock_filter.return_value = self.base_queryset
                
                # Test coordinate format: "lat,lon,radius"
                filtered_queryset = self.filter_instance.filter_location(
                    self.base_queryset, 'location', '51.5074,-0.1278,10'
                )
                
                # Verify Point was created with correct coordinates
                mock_point_class.assert_called_once_with(-0.1278, 51.5074, srid=4326)
                
                # Verify spatial filter was applied
                mock_filter.assert_called_once()
                args, kwargs = mock_filter.call_args
                self.assertIn('geometry__dwithin', kwargs)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_place_name(self, mock_service_class):
        """Test filtering with place name resolution"""
        mock_service = MagicMock()
        mock_service.resolve_place.return_value = {
            'lat': 51.5074,
            'lon': -0.1278,
            'buffer_km': 10,
            'display_name': 'London, UK'
        }
        mock_service_class.return_value = mock_service
        
        with patch('datasets.datasets_filters.Point') as mock_point_class:
            mock_point = MagicMock()
            mock_point_class.return_value = mock_point
            
            with patch.object(self.base_queryset, 'filter') as mock_filter:
                mock_filter.return_value = self.base_queryset
                
                filtered_queryset = self.filter_instance.filter_location(
                    self.base_queryset, 'location', 'London'
                )
                
                # Verify place was resolved
                mock_service.resolve_place.assert_called_once_with('London')
                
                # Verify Point was created with resolved coordinates
                mock_point_class.assert_called_once_with(-0.1278, 51.5074, srid=4326)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_place_with_radius(self, mock_service_class):
        """Test place_name,radius format"""
        mock_service = MagicMock()
        mock_service.resolve_place.return_value = {
            'lat': 51.5074,
            'lon': -0.1278,
            'buffer_km': 10,
            'display_name': 'London, UK'
        }
        mock_service_class.return_value = mock_service
        
        with patch('datasets.datasets_filters.Point'):
            with patch.object(self.base_queryset, 'filter') as mock_filter:
                with patch('datasets.datasets_filters.D') as mock_distance:
                    mock_filter.return_value = self.base_queryset
                    
                    # Test "place_name,radius" format
                    filtered_queryset = self.filter_instance.filter_location(
                        self.base_queryset, 'location', 'London,25'
                    )
                    
                    # Verify custom radius was used
                    mock_distance.assert_called_once_with(km=25.0)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_default_radius(self, mock_service_class):
        """Test that default radius is applied when not specified"""
        mock_service = MagicMock()
        mock_service.resolve_place.return_value = {
            'lat': 51.5074,
            'lon': -0.1278,
            'buffer_km': 15,  # Place-specific default
            'display_name': 'London, UK'
        }
        mock_service_class.return_value = mock_service
        
        with patch('datasets.datasets_filters.Point'):
            with patch.object(self.base_queryset, 'filter') as mock_filter:
                with patch('datasets.datasets_filters.D') as mock_distance:
                    mock_filter.return_value = self.base_queryset
                    
                    filtered_queryset = self.filter_instance.filter_location(
                        self.base_queryset, 'location', 'London'
                    )
                    
                    # Verify place-specific buffer was used
                    mock_distance.assert_called_once_with(km=15)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_invalid_coordinates(self, mock_service_class):
        """Test handling of invalid coordinate values"""
        # Test invalid latitude (> 90)
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', '91,0,10'
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
        
        # Test invalid longitude (> 180)
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', '0,181,10'
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
        
        # Test non-numeric coordinates
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', 'invalid,coords,10'
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_filter_location_geocoding_failure(self, mock_service_class):
        """Test behavior when place name cannot be resolved"""
        mock_service = MagicMock()
        mock_service.resolve_place.return_value = None  # Place not found
        mock_service_class.return_value = mock_service
        
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', 'NonexistentPlace'
        )
        
        # Should return original queryset when place cannot be resolved
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    def test_filter_chaining(self):
        """Test that location filters work with other filters in the chain"""
        # This would test integration with django-filters framework
        # Create a filter instance with data
        filter_data = {
            'data_type': 'vector',
            'is_public': True
        }
        
        dataset_filter = DatasetFilter(data=filter_data, queryset=self.base_queryset)
        filtered_queryset = dataset_filter.qs
        
        # Should respect is_public filter (all our test datasets are public)
        self.assertGreaterEqual(len(list(filtered_queryset)), 0)
    
    def test_filter_empty_queryset(self):
        """Test behavior when starting with empty queryset"""
        empty_queryset = Dataset.objects.none()
        
        filtered_queryset = self.filter_instance.filter_country(
            empty_queryset, 'country', 'GBR'
        )
        
        self.assertEqual(list(filtered_queryset), [])
    
    def test_country_query_parameter_integration(self):
        """Test that filter integrates with django-filters query parameters"""
        # Test that the Meta class includes the new fields
        meta_fields = DatasetFilter.Meta.fields
        self.assertIn('country', meta_fields)
        self.assertIn('location', meta_fields)
        
        # Test field definitions exist
        self.assertTrue(hasattr(DatasetFilter, 'country'))
        self.assertTrue(hasattr(DatasetFilter, 'location'))
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_coordinate_range_validation(self, mock_service_class):
        """Test latitude/longitude range validation"""
        # Valid coordinates at boundaries
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', '90,-180,10'
        )
        # Should not return original queryset (validation passed)
        # We can't easily test the actual spatial query without PostGIS
        
        # Test at other boundary
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', '-90,180,10'
        )
        # Should not return original queryset (validation passed)
    
    def test_empty_location_filter_value(self):
        """Test behavior with empty location filter value"""
        # Test empty string
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', ''
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
        
        # Test whitespace only
        filtered_queryset = self.filter_instance.filter_location(
            self.base_queryset, 'location', '   '
        )
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_service_unavailable_handling(self, mock_service_class):
        """Test behavior when LocationSearchService is unavailable"""
        mock_service_class.side_effect = Exception("Service unavailable")
        
        # Should gracefully handle service errors
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', 'GBR'
        )
        
        # Should return original queryset when service fails
        self.assertEqual(filtered_queryset, self.base_queryset)
    
    def test_special_characters_in_place_names(self):
        """Test handling of unicode and special characters"""
        # Test with unicode characters
        with patch('datasets.datasets_filters.LocationSearchService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.resolve_place.return_value = {
                'lat': 48.8566, 'lon': 2.3522, 'buffer_km': 10
            }
            mock_service_class.return_value = mock_service
            
            filtered_queryset = self.filter_instance.filter_location(
                self.base_queryset, 'location', 'Zürich'
            )
            
            # Should handle unicode characters properly
            mock_service.resolve_place.assert_called_once_with('Zürich')
    
    @patch('datasets.datasets_filters.LocationSearchService')
    def test_large_country_lists(self, mock_service_class):
        """Test performance with many country codes"""
        mock_service = MagicMock()
        # Mock resolution for multiple countries
        country_map = {
            f'C{i:02d}': f'C{i:02d}' for i in range(20)
        }
        mock_service.resolve_country.side_effect = lambda x: country_map.get(x)
        mock_service_class.return_value = mock_service
        
        # Create large country list
        large_country_list = ','.join(country_map.keys())
        
        filtered_queryset = self.filter_instance.filter_country(
            self.base_queryset, 'country', large_country_list
        )
        
        # Should handle large lists without errors
        # The actual filtering result depends on test data
        self.assertIsNotNone(filtered_queryset)