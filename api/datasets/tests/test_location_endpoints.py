"""
Tests for DatasetViewSet location endpoints

Comprehensive test suite for the new location-based dataset search endpoints:
- search-by-location
- search-by-country  
- location-suggestions

Tests cover success cases, error handling, response format validation,
and integration with LocationSearchService.
"""

import pytest
import json
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status

from ..datasets_models import Dataset
from api.core.models import DataSource


class LocationEndpointsTest(APITestCase):
    """Test suite for DatasetViewSet location endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        
        # Create test data source
        self.data_source = DataSource.objects.create(
            name="Test Source",
            source_type="api"
        )
        
        # Create test datasets with geographic coverage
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
        
        self.multi_country_dataset = Dataset.objects.create(
            title="Multi-Country Dataset",
            description="Dataset covering multiple countries",
            data_source=self.data_source,
            external_id="multi_001",
            countries_covered=['GBR', 'FRA', 'DEU'],
            is_public=True,
            is_available=True
        )
        
        # Create private dataset (should be excluded)
        self.private_dataset = Dataset.objects.create(
            title="Private Dataset",
            data_source=self.data_source,
            external_id="private_001",
            countries_covered=['GBR'],
            is_public=False,
            is_available=True
        )
    
    def tearDown(self):
        """Clean up test data"""
        Dataset.objects.all().delete()
        DataSource.objects.all().delete()
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_location_with_place_name(self, mock_service_class):
        """Test search-by-location endpoint with place name"""
        # Mock LocationSearchService
        mock_service = MagicMock()
        mock_service.search_datasets_by_place.return_value = Dataset.objects.filter(
            id__in=[self.uk_dataset.id, self.multi_country_dataset.id]
        )
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {'q': 'London'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify response structure
        data = response.json()
        self.assertIn('results', data)
        self.assertIn('count', data)
        self.assertEqual(data['count'], 2)
        
        # Verify datasets in response
        dataset_ids = [result['id'] for result in data['results']]
        self.assertIn(self.uk_dataset.id, dataset_ids)
        self.assertIn(self.multi_country_dataset.id, dataset_ids)
        
        # Verify service was called correctly
        mock_service.search_datasets_by_place.assert_called_once_with(
            'London', radius_km=None, country_code=None
        )
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_location_with_coordinates(self, mock_service_class):
        """Test search-by-location endpoint with coordinates"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_place.return_value = Dataset.objects.filter(
            id=self.uk_dataset.id
        )
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {
            'q': '51.5074,-0.1278',
            'radius_km': '15'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify service called with radius
        mock_service.search_datasets_by_place.assert_called_once_with(
            '51.5074,-0.1278', radius_km=15, country_code=None
        )
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_location_with_country_filter(self, mock_service_class):
        """Test search-by-location endpoint with country filter"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_place.return_value = Dataset.objects.filter(
            id=self.uk_dataset.id
        )
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {
            'q': 'London',
            'country_code': 'GB'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify service called with country filter
        mock_service.search_datasets_by_place.assert_called_once_with(
            'London', radius_km=None, country_code='GB'
        )
    
    def test_search_by_location_missing_query(self):
        """Test search-by-location endpoint with missing query parameter"""
        url = reverse('dataset-search-by-location')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('Query parameter', response.json()['error'])
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_location_empty_results(self, mock_service_class):
        """Test search-by-location endpoint with no matching datasets"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_place.return_value = Dataset.objects.none()
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {'q': 'NonexistentPlace'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)
        self.assertEqual(len(data['results']), 0)
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_location_service_error(self, mock_service_class):
        """Test search-by-location endpoint when service raises exception"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_place.side_effect = Exception("Service error")
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {'q': 'London'})
        
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn('error', response.json())
    
    def test_search_by_location_invalid_radius(self):
        """Test search-by-location endpoint with invalid radius parameter"""
        url = reverse('dataset-search-by-location')
        response = self.client.get(url, {
            'q': 'London',
            'radius_km': 'invalid'
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('radius_km', response.json()['error'])
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_country_single_code(self, mock_service_class):
        """Test search-by-country endpoint with single country code"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_country.return_value = Dataset.objects.filter(
            id__in=[self.uk_dataset.id, self.multi_country_dataset.id]
        )
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-country')
        response = self.client.get(url, {'country_code': 'GBR'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        self.assertEqual(data['count'], 2)
        
        # Verify correct datasets returned
        dataset_ids = [result['id'] for result in data['results']]
        self.assertIn(self.uk_dataset.id, dataset_ids)
        self.assertIn(self.multi_country_dataset.id, dataset_ids)
        self.assertNotIn(self.private_dataset.id, dataset_ids)
        
        # Verify service called correctly
        mock_service.search_datasets_by_country.assert_called_once_with('GBR')
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_country_iso2_code(self, mock_service_class):
        """Test search-by-country endpoint with ISO-2 code"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_country.return_value = Dataset.objects.filter(
            id=self.uk_dataset.id
        )
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-country')
        response = self.client.get(url, {'country_code': 'GB'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_service.search_datasets_by_country.assert_called_once_with('GB')
    
    def test_search_by_country_missing_code(self):
        """Test search-by-country endpoint with missing country_code parameter"""
        url = reverse('dataset-search-by-country')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('country_code', response.json()['error'])
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_country_invalid_code(self, mock_service_class):
        """Test search-by-country endpoint with invalid country code"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_country.return_value = Dataset.objects.none()
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-country')
        response = self.client.get(url, {'country_code': 'INVALID'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_search_by_country_service_error(self, mock_service_class):
        """Test search-by-country endpoint when service raises exception"""
        mock_service = MagicMock()
        mock_service.search_datasets_by_country.side_effect = Exception("Service error")
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-search-by-country')
        response = self.client.get(url, {'country_code': 'GBR'})
        
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn('error', response.json())
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_location_suggestions_success(self, mock_service_class):
        """Test location-suggestions endpoint with successful response"""
        mock_service = MagicMock()
        mock_suggestions = [
            {
                'name': 'London',
                'display_name': 'London, England, UK',
                'country_code': 'GBR',
                'place_type': 'city',
                'lat': 51.5074,
                'lon': -0.1278
            },
            {
                'name': 'Londonderry',
                'display_name': 'Londonderry, Northern Ireland, UK',
                'country_code': 'GBR',
                'place_type': 'city',
                'lat': 54.9966,
                'lon': -7.3086
            }
        ]
        mock_service.get_location_suggestions.return_value = mock_suggestions
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'Lon'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify response structure
        data = response.json()
        self.assertIn('suggestions', data)
        self.assertEqual(len(data['suggestions']), 2)
        
        # Verify suggestion content
        suggestion = data['suggestions'][0]
        self.assertIn('name', suggestion)
        self.assertIn('display_name', suggestion)
        self.assertIn('country_code', suggestion)
        self.assertIn('place_type', suggestion)
        self.assertIn('lat', suggestion)
        self.assertIn('lon', suggestion)
        
        # Verify service called with correct parameters
        mock_service.get_location_suggestions.assert_called_once_with('Lon', limit=10)
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_location_suggestions_custom_limit(self, mock_service_class):
        """Test location-suggestions endpoint with custom limit parameter"""
        mock_service = MagicMock()
        mock_service.get_location_suggestions.return_value = []
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'Lon', 'limit': '5'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_service.get_location_suggestions.assert_called_once_with('Lon', limit=5)
    
    def test_location_suggestions_missing_query(self):
        """Test location-suggestions endpoint with missing query parameter"""
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('Query parameter', response.json()['error'])
    
    def test_location_suggestions_short_query(self):
        """Test location-suggestions endpoint with query too short"""
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'a'})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('at least 2 characters', response.json()['error'])
    
    def test_location_suggestions_invalid_limit(self):
        """Test location-suggestions endpoint with invalid limit parameter"""
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'London', 'limit': 'invalid'})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())
        self.assertIn('limit', response.json()['error'])
    
    def test_location_suggestions_limit_bounds(self):
        """Test location-suggestions endpoint with limit parameter bounds"""
        url = reverse('dataset-location-suggestions')
        
        # Test limit too high
        response = self.client.get(url, {'q': 'London', 'limit': '101'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # Test limit too low
        response = self.client.get(url, {'q': 'London', 'limit': '0'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_location_suggestions_empty_results(self, mock_service_class):
        """Test location-suggestions endpoint with no matching suggestions"""
        mock_service = MagicMock()
        mock_service.get_location_suggestions.return_value = []
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'NonexistentPlace'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data['suggestions']), 0)
    
    @patch('datasets.services.location_search.LocationSearchService')
    def test_location_suggestions_service_error(self, mock_service_class):
        """Test location-suggestions endpoint when service raises exception"""
        mock_service = MagicMock()
        mock_service.get_location_suggestions.side_effect = Exception("Service error")
        mock_service_class.return_value = mock_service
        
        url = reverse('dataset-location-suggestions')
        response = self.client.get(url, {'q': 'London'})
        
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn('error', response.json())
    
    def test_endpoint_response_format(self):
        """Test that all endpoints return consistent response formats"""
        # Test search-by-location format
        with patch('datasets.services.location_search.LocationSearchService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.search_datasets_by_place.return_value = Dataset.objects.filter(id=self.uk_dataset.id)
            mock_service_class.return_value = mock_service
            
            url = reverse('dataset-search-by-location')
            response = self.client.get(url, {'q': 'London'})
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            data = response.json()
            
            # Verify pagination format
            self.assertIn('count', data)
            self.assertIn('next', data)
            self.assertIn('previous', data)
            self.assertIn('results', data)
            
            # Verify dataset serialization format
            if data['results']:
                dataset = data['results'][0]
                required_fields = ['id', 'title', 'description', 'data_source', 'format']
                for field in required_fields:
                    self.assertIn(field, dataset)
    
    def test_private_datasets_excluded(self):
        """Test that private datasets are excluded from all location endpoints"""
        with patch('datasets.services.location_search.LocationSearchService') as mock_service_class:
            mock_service = MagicMock()
            
            # Mock service to return only public datasets
            public_queryset = Dataset.objects.filter(is_public=True, is_available=True)
            mock_service.search_datasets_by_place.return_value = public_queryset
            mock_service.search_datasets_by_country.return_value = public_queryset
            mock_service_class.return_value = mock_service
            
            # Test search-by-location excludes private datasets
            url = reverse('dataset-search-by-location')
            response = self.client.get(url, {'q': 'London'})
            data = response.json()
            dataset_ids = [result['id'] for result in data['results']]
            self.assertNotIn(self.private_dataset.id, dataset_ids)
            
            # Test search-by-country excludes private datasets
            url = reverse('dataset-search-by-country')
            response = self.client.get(url, {'country_code': 'GBR'})
            data = response.json()
            dataset_ids = [result['id'] for result in data['results']]
            self.assertNotIn(self.private_dataset.id, dataset_ids)
    
    def test_pagination_integration(self):
        """Test that location endpoints work with pagination"""
        with patch('datasets.services.location_search.LocationSearchService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.search_datasets_by_place.return_value = Dataset.objects.filter(
                id__in=[self.uk_dataset.id, self.france_dataset.id, self.multi_country_dataset.id]
            )
            mock_service_class.return_value = mock_service
            
            url = reverse('dataset-search-by-location')
            response = self.client.get(url, {'q': 'London', 'page_size': '2'})
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            data = response.json()
            
            # Should have pagination with page_size=2
            self.assertEqual(len(data['results']), 2)
            self.assertEqual(data['count'], 3)  # Total count
            
            # Should have next page link if more results
            if data['count'] > 2:
                self.assertIsNotNone(data['next'])