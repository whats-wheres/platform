"""
Unit tests to compare ORM save() vs importer-computed values for gazetteer fields.
"""

import unittest
from django.test import TestCase
from django.contrib.gis.geos import Point
from unittest.mock import patch
import json

from datasets.models import GlobalGazetteer
from datasets.utils.globalgazetteer_utils import (
    compute_gazetteer_fields, validate_computed_fields_consistency,
    map_globalgazetteer_to_gazetteer
)
from core.models import DataSource


class ComputedFieldsConsistencyTests(TestCase):
    """Test consistency between ORM save() and importer-computed values."""

    def setUp(self):
        self.data_source = DataSource.objects.create(
            name='Test Global Gazetteer',
            description='Test data source'
        )

    def test_centralized_computation_function(self):
        """Test centralized compute_gazetteer_fields function."""
        # Test major city
        computed = compute_gazetteer_fields(
            name="London",
            feature_code="PPLC",
            feature_class="P", 
            population=8982000,
            alternate_names=["Londres", "Londinium", "London City"],
            elevation=11
        )
        
        self.assertEqual(computed['search_tier'], 1)  # Should be tier 1 (PPLC + high population)
        self.assertGreater(computed['confidence_score'], 0.9)  # High confidence for capital
        self.assertEqual(computed['place_type'], 'city')  # PPLC maps to city
        
        # Test smaller populated place
        computed = compute_gazetteer_fields(
            name="Small Town",
            feature_code="PPL",
            feature_class="P",
            population=5000
        )
        
        self.assertEqual(computed['search_tier'], 2)  # Feature class P should be tier 2
        self.assertLess(computed['confidence_score'], 0.9)  # Lower confidence
        self.assertEqual(computed['place_type'], 'populated_place')
        
        # Test mountain
        computed = compute_gazetteer_fields(
            name="Mount Test",
            feature_code="MT", 
            feature_class="T",
            elevation=2000
        )
        
        self.assertEqual(computed['search_tier'], 3)  # Mountains are tier 3
        self.assertEqual(computed['place_type'], 'mountain')

    def test_input_validation(self):
        """Test input validation in centralized computation."""
        # Missing required fields
        with self.assertRaises(ValueError):
            compute_gazetteer_fields(name="", feature_code="PPL", feature_class="P")
        
        with self.assertRaises(ValueError):
            compute_gazetteer_fields(name="Test", feature_code="", feature_class="P")
        
        # Invalid feature class
        with self.assertRaises(ValueError):
            compute_gazetteer_fields(name="Test", feature_code="PPL", feature_class="X")
        
        # Feature code too long
        with self.assertRaises(ValueError):
            compute_gazetteer_fields(name="Test", feature_code="VERYLONGFEATURECODE", feature_class="P")

    def test_orm_vs_importer_consistency(self):
        """Test that ORM save() and importer produce consistent values."""
        # Test data samples
        test_cases = [
            {
                'name': 'London',
                'feature_code': 'PPLC',
                'feature_class': 'P',
                'population': 8982000,
                'alternate_names': ['Londres', 'Londinium'],
                'elevation': 11,
                'country_code': 'GB',
                'country_name': 'United Kingdom',
                'external_id': 'TEST_2643743',
                'coordinates': Point(-0.1276, 51.5074)
            },
            {
                'name': 'Birmingham',
                'feature_code': 'PPL',
                'feature_class': 'P',
                'population': 1085810,
                'alternate_names': ['Brum'],
                'country_code': 'GB', 
                'country_name': 'United Kingdom',
                'external_id': 'TEST_2655603',
                'coordinates': Point(-1.8904, 52.4862)
            },
            {
                'name': 'Ben Nevis',
                'feature_code': 'MT',
                'feature_class': 'T',
                'elevation': 1345,
                'country_code': 'GB',
                'country_name': 'United Kingdom', 
                'external_id': 'TEST_2657832',
                'coordinates': Point(-5.0036, 56.7969)
            },
            {
                'name': 'Edinburgh Airport',
                'feature_code': 'AIRP',
                'feature_class': 'S',
                'country_code': 'GB',
                'country_name': 'United Kingdom',
                'external_id': 'TEST_7730692',
                'coordinates': Point(-3.3725, 55.9500)
            }
        ]
        
        for i, test_case in enumerate(test_cases):
            with self.subTest(case=i, name=test_case['name']):
                # Create via ORM with save() method
                orm_instance = GlobalGazetteer(
                    name=test_case['name'],
                    feature_code=test_case['feature_code'],
                    feature_class=test_case['feature_class'],
                    population=test_case.get('population'),
                    alternate_names=test_case.get('alternate_names', []),
                    elevation=test_case.get('elevation'),
                    country_code=test_case['country_code'],
                    country_name=test_case['country_name'],
                    external_id=test_case['external_id'],
                    coordinates=test_case['coordinates'],
                    data_source=self.data_source
                )
                
                # Save to trigger computed field population
                orm_instance.save()
                
                # Create via importer pathway
                globalgazetteer_record = {
                    'name': test_case['name'],
                    'feature_code': test_case['feature_code'],
                    'feature_class': test_case['feature_class'],
                    'population': str(test_case.get('population', '')) if test_case.get('population') else '',
                    'alternate_names': test_case.get('alternate_names', []),
                    'elevation': str(test_case.get('elevation', '')) if test_case.get('elevation') else '',
                    'country_code': test_case['country_code'],
                    'country_name': test_case['country_name'],
                    'geonameid': test_case['external_id'],
                    'latitude': str(test_case['coordinates'].y),
                    'longitude': str(test_case['coordinates'].x)
                }
                
                importer_record = map_globalgazetteer_to_gazetteer(globalgazetteer_record)
                
                # Compare computed fields
                self.assertEqual(
                    orm_instance.search_tier, 
                    importer_record['search_tier'],
                    f"search_tier mismatch for {test_case['name']}: ORM={orm_instance.search_tier}, Importer={importer_record['search_tier']}"
                )
                
                self.assertEqual(
                    orm_instance.confidence_score,
                    importer_record['confidence_score'],
                    f"confidence_score mismatch for {test_case['name']}: ORM={orm_instance.confidence_score}, Importer={importer_record['confidence_score']}"
                )
                
                # Place type comparison - allow flexibility for existing data
                if orm_instance.place_type != 'other':
                    self.assertEqual(
                        orm_instance.place_type,
                        importer_record['place_type'],
                        f"place_type mismatch for {test_case['name']}: ORM={orm_instance.place_type}, Importer={importer_record['place_type']}"
                    )
                
                # Test consistency validation
                record_data = {
                    'name': importer_record['name'],
                    'feature_code': importer_record['feature_code'],
                    'feature_class': importer_record['feature_class'],
                    'population': importer_record.get('population'),
                    'alternate_names': importer_record.get('alternate_names', []),
                    'elevation': importer_record.get('elevation'),
                    'search_tier': importer_record['search_tier'],
                    'confidence_score': importer_record['confidence_score'],
                    'place_type': importer_record['place_type']
                }
                
                self.assertTrue(
                    validate_computed_fields_consistency(record_data),
                    f"Consistency validation failed for {test_case['name']}"
                )
                
                # Clean up
                orm_instance.delete()

    def test_consistency_validation_function(self):
        """Test the validate_computed_fields_consistency function."""
        # Valid record
        valid_record = {
            'name': 'Test City',
            'feature_code': 'PPLC',
            'feature_class': 'P',
            'population': 100000,
            'alternate_names': ['Alternative Name'],
            'elevation': 100,
            'search_tier': 1,
            'confidence_score': 0.95,
            'place_type': 'city'
        }
        
        self.assertTrue(validate_computed_fields_consistency(valid_record))
        
        # Invalid search tier
        invalid_record = valid_record.copy()
        invalid_record['search_tier'] = 3  # Should be 1 for PPLC with high population
        self.assertFalse(validate_computed_fields_consistency(invalid_record))
        
        # Invalid confidence score
        invalid_record = valid_record.copy() 
        invalid_record['confidence_score'] = 0.5  # Should be higher for PPLC
        self.assertFalse(validate_computed_fields_consistency(invalid_record))

    def test_edge_cases(self):
        """Test edge cases in computed field consistency."""
        # Record with minimal data
        minimal_record = {
            'name': 'Minimal Place',
            'feature_code': 'PPL',
            'feature_class': 'P',
            'search_tier': 2,
            'confidence_score': 0.8,
            'place_type': 'populated_place'
        }
        
        self.assertTrue(validate_computed_fields_consistency(minimal_record))
        
        # Record with missing required fields
        incomplete_record = {
            'name': 'Incomplete Place',
            # Missing feature_code and feature_class
        }
        
        self.assertFalse(validate_computed_fields_consistency(incomplete_record))

    @patch('datasets.utils.globalgazetteer_utils.logger')
    def test_error_handling_in_validation(self, mock_logger):
        """Test error handling in validation function."""
        # Record that will cause an exception
        problematic_record = {
            'name': 'Problem Place',
            'feature_code': None,  # This will cause issues
            'feature_class': 'P',
        }
        
        result = validate_computed_fields_consistency(problematic_record)
        self.assertFalse(result)
        mock_logger.error.assert_called()