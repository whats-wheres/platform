"""
Tests for the automated licensing detection system.

Tests cover:
1. Base detector classes (KISS and SOLID compliance)
2. Pattern matching logic
3. Source-specific detection rules
4. Integration with harvester system
5. Edge cases and error handling
"""

import unittest
from unittest.mock import patch, MagicMock
from decimal import Decimal

from datasets.utils.licensing_detection import (
    LegalLicensingDetector, PricingDetector, AccessRequirementsDetector,
    LicensingClassifier, DetectionResult, classify_dataset_licensing
)
from datasets.utils.source_specific_detection import (
    SourceSpecificLicensingClassifier, OrdnanceSurveyDetector,
    USGSDetector, NASADetector, ESADetector,
    classify_dataset_with_source_rules
)


class TestLegalLicensingDetector(unittest.TestCase):
    """Test the LegalLicensingDetector class."""

    def setUp(self):
        self.detector = LegalLicensingDetector()

    def test_public_domain_detection(self):
        """Test detection of public domain licensing."""
        metadata = {
            'licence': 'This data is in the public domain',
            'title': 'Test Dataset'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'public_domain')
        self.assertGreater(result.confidence, 0.5)
        self.assertIn('public domain', result.reasoning.lower())

    def test_creative_commons_detection(self):
        """Test detection of Creative Commons licenses."""
        metadata = {
            'license': 'Creative Commons Attribution (CC BY)',
            'title': 'Test Dataset'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'cc_by')
        self.assertGreater(result.confidence, 0.5)

    def test_open_government_detection(self):
        """Test detection of Open Government Licence."""
        metadata = {
            'rights': 'Open Government Licence',
            'licensing': 'OGL v3.0'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'open_government')
        self.assertGreater(result.confidence, 0.5)

    def test_proprietary_detection(self):
        """Test detection of proprietary licensing."""
        metadata = {
            'licence': 'All rights reserved. Commercial license required.',
            'copyright': 'Copyright 2024 Example Corp'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'proprietary')
        self.assertGreater(result.confidence, 0.5)

    def test_unknown_licensing(self):
        """Test handling of unknown licensing information."""
        metadata = {
            'title': 'Test Dataset',
            'description': 'Some dataset without licensing info'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'unknown')
        self.assertLess(result.confidence, 0.5)

    def test_generic_open_fallback(self):
        """Test fallback to open government for generic 'open' indicators."""
        metadata = {
            'licence': 'Open data, free to use',
            'description': 'Freely available dataset'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'open_government')
        self.assertLess(result.confidence, 0.5)  # Low confidence for generic match


class TestPricingDetector(unittest.TestCase):
    """Test the PricingDetector class."""

    def setUp(self):
        self.detector = PricingDetector()

    def test_free_detection(self):
        """Test detection of free pricing."""
        metadata = {
            'cost': 'Free of charge',
            'price': 'No cost',
            'title': 'Free Dataset'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'free')
        self.assertGreater(result.confidence, 0.5)

    def test_paid_detection(self):
        """Test detection of paid pricing."""
        metadata = {
            'pricing_model': 'Payment required',
            'fee': '£50 per dataset',
            'commercial_constraints': 'Commercial fee applies'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'paid')
        self.assertGreater(result.confidence, 0.5)

    def test_freemium_detection(self):
        """Test detection of freemium pricing."""
        metadata = {
            'pricing_model': 'Basic access is free, premium features require payment',
            'description': 'Freemium model with free tier'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'freemium')
        self.assertGreater(result.confidence, 0.5)

    def test_subscription_detection(self):
        """Test detection of subscription pricing."""
        metadata = {
            'billing': 'Monthly subscription required',
            'access_constraints': 'Annual membership fee'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'subscription')
        self.assertGreater(result.confidence, 0.5)

    def test_government_source_heuristic(self):
        """Test heuristic for government sources being free."""
        metadata = {
            'data_source': 'UK Government',
            'provider': 'USGS',
            'title': 'Government Dataset'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'free')
        self.assertGreater(result.confidence, 0.3)


class TestAccessRequirementsDetector(unittest.TestCase):
    """Test the AccessRequirementsDetector class."""

    def setUp(self):
        self.detector = AccessRequirementsDetector()

    def test_none_detection(self):
        """Test detection of no access requirements."""
        metadata = {
            'access_constraints': 'No registration required',
            'access_method': 'Public access, anonymous download'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'none')
        self.assertGreater(result.confidence, 0.5)

    def test_registration_detection(self):
        """Test detection of registration requirements."""
        metadata = {
            'access_requirements': 'User registration required',
            'access_method': 'Sign up to access data'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'registration')
        self.assertGreater(result.confidence, 0.5)

    def test_authentication_detection(self):
        """Test detection of authentication requirements."""
        metadata = {
            'security_constraints': 'Login required',
            'access_control': 'Password protected access'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'authentication')
        self.assertGreater(result.confidence, 0.5)

    def test_approval_detection(self):
        """Test detection of approval requirements."""
        metadata = {
            'access_constraints': 'Manual approval required',
            'access_requirements': 'Application process for data access'
        }
        result = self.detector.detect(metadata)

        self.assertEqual(result.value, 'approval')
        self.assertGreater(result.confidence, 0.5)

    def test_url_based_detection(self):
        """Test detection based on URL patterns."""
        metadata = {
            'source_url': 'https://example.com/login/data',
            'access_url': 'https://data.gov.uk/register/dataset'
        }
        result = self.detector.detect(metadata)

        self.assertIn(result.value, ['authentication', 'registration'])
        self.assertGreater(result.confidence, 0.2)


class TestLicensingClassifier(unittest.TestCase):
    """Test the main LicensingClassifier coordinator class."""

    def setUp(self):
        self.classifier = LicensingClassifier()

    def test_complete_classification(self):
        """Test classification across all three dimensions."""
        metadata = {
            'title': 'Test Dataset',
            'licence': 'Creative Commons Attribution',
            'cost': 'Free',
            'access_requirements': 'Registration required'
        }
        results = self.classifier.classify_dataset(metadata)

        # Check all three dimensions are present
        self.assertIn('licensing', results)
        self.assertIn('pricing', results)
        self.assertIn('access_requirements', results)

        # Check result types
        for result in results.values():
            self.assertIsInstance(result, DetectionResult)
            self.assertIsInstance(result.value, str)
            self.assertIsInstance(result.confidence, float)
            self.assertIsInstance(result.reasoning, str)

    def test_simplified_results(self):
        """Test simplified results method."""
        metadata = {
            'title': 'Test Dataset',
            'licence': 'Public domain',
            'cost': 'Free',
            'access_method': 'Direct download'
        }
        results = self.classifier.get_simplified_results(metadata)

        # Check simplified format
        self.assertIsInstance(results, dict)
        self.assertEqual(len(results), 3)
        for key, value in results.items():
            self.assertIsInstance(key, str)
            self.assertIsInstance(value, str)

    def test_error_handling(self):
        """Test handling of errors during detection."""
        # Test with malformed metadata
        metadata = None
        results = self.classifier.classify_dataset(metadata)

        # Should return default values on error
        self.assertEqual(len(results), 3)
        for result in results.values():
            self.assertEqual(result.value, 'unknown')
            self.assertEqual(result.confidence, 0.0)


class TestOrdnanceSurveyDetector(unittest.TestCase):
    """Test Ordnance Survey source-specific detection."""

    def test_os_dataset_detection(self):
        """Test detection of OS datasets."""
        metadata = {
            'data_source': 'Ordnance Survey',
            'title': 'OS Open Roads',
            'provider': 'Ordnance Survey',
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-roads'
        }
        results = OrdnanceSurveyDetector.detect_os_licensing(metadata)

        self.assertIn('licensing', results)
        self.assertIn('pricing', results)
        self.assertIn('access_requirements', results)

        self.assertEqual(results['licensing'].value, 'open_government')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertGreater(results['licensing'].confidence, 0.8)

    def test_os_premium_product_detection(self):
        """Test detection of OS premium products."""
        metadata = {
            'data_source': 'Ordnance Survey',
            'title': 'OS MasterMap Topography Layer',
            'description': 'Premium detailed mapping product'
        }
        results = OrdnanceSurveyDetector.detect_os_licensing(metadata)

        self.assertEqual(results['pricing'].value, 'paid')
        self.assertEqual(results['access_requirements'].value, 'approval')

    def test_non_os_dataset(self):
        """Test that non-OS datasets are not processed."""
        metadata = {
            'data_source': 'USGS',
            'title': 'US Topographic Map'
        }
        results = OrdnanceSurveyDetector.detect_os_licensing(metadata)

        self.assertEqual(results, {})


class TestUSGSDetector(unittest.TestCase):
    """Test USGS source-specific detection."""

    def test_usgs_dataset_detection(self):
        """Test detection of USGS datasets."""
        metadata = {
            'data_source': 'USGS',
            'provider': 'United States Geological Survey',
            'source_url': 'https://www.usgs.gov/core-science-systems/eros'
        }
        results = USGSDetector.detect_usgs_licensing(metadata)

        self.assertEqual(results['licensing'].value, 'public_domain')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertEqual(results['access_requirements'].value, 'none')
        self.assertGreater(results['licensing'].confidence, 0.9)


class TestNASADetector(unittest.TestCase):
    """Test NASA source-specific detection."""

    def test_nasa_dataset_detection(self):
        """Test detection of NASA datasets."""
        metadata = {
            'data_source': 'NASA',
            'source_url': 'https://earthdata.nasa.gov/data'
        }
        results = NASADetector.detect_nasa_licensing(metadata)

        self.assertEqual(results['licensing'].value, 'public_domain')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertGreater(results['licensing'].confidence, 0.9)

    def test_nasa_earthdata_registration(self):
        """Test detection of Earthdata registration requirements."""
        metadata = {
            'data_source': 'NASA',
            'source_url': 'https://cmr.earthdata.nasa.gov/search',
            'description': 'Data from NASA EOSDIS DAAC'
        }
        results = NASADetector.detect_nasa_licensing(metadata)

        self.assertEqual(results['access_requirements'].value, 'registration')


class TestESADetector(unittest.TestCase):
    """Test ESA source-specific detection."""

    def test_esa_dataset_detection(self):
        """Test detection of ESA datasets."""
        metadata = {
            'data_source': 'ESA',
            'provider': 'European Space Agency',
            'source_url': 'https://www.esa.int/Applications/Observing_the_Earth'
        }
        results = ESADetector.detect_esa_licensing(metadata)

        self.assertEqual(results['licensing'].value, 'open_government')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertEqual(results['access_requirements'].value, 'registration')

    def test_copernicus_detection(self):
        """Test detection of Copernicus/Sentinel data."""
        metadata = {
            'data_source': 'ESA',
            'title': 'Sentinel-2 Level-1C',
            'description': 'Copernicus Sentinel satellite data'
        }
        results = ESADetector.detect_esa_licensing(metadata)

        self.assertEqual(results['licensing'].value, 'open_government')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertEqual(results['access_requirements'].value, 'registration')


class TestSourceSpecificLicensingClassifier(unittest.TestCase):
    """Test the enhanced source-specific classifier."""

    def setUp(self):
        self.classifier = SourceSpecificLicensingClassifier()

    def test_source_specific_classification(self):
        """Test that source-specific rules are applied when matched."""
        metadata = {
            'data_source': 'USGS',
            'title': 'USGS Topographic Map',
            'source_url': 'https://www.usgs.gov/data'
        }
        results = self.classifier.classify_dataset(metadata)

        # Should use USGS-specific rules
        self.assertEqual(results['licensing'].value, 'public_domain')
        self.assertEqual(results['pricing'].value, 'free')
        self.assertGreater(results['licensing'].confidence, 0.9)

    def test_fallback_to_base_detection(self):
        """Test fallback to base detection when no source-specific rules match."""
        metadata = {
            'data_source': 'Unknown Provider',
            'title': 'Generic Dataset',
            'licence': 'Creative Commons BY'
        }
        results = self.classifier.classify_dataset(metadata)

        # Should use base detection
        self.assertEqual(results['licensing'].value, 'cc_by')
        self.assertIn('licensing', results)
        self.assertIn('pricing', results)
        self.assertIn('access_requirements', results)

    def test_error_handling_in_source_detection(self):
        """Test error handling when source detectors fail."""
        # Mock a source detector to raise an exception
        with patch.object(self.classifier.source_detectors[0], '__call__', side_effect=Exception("Test error")):
            metadata = {
                'data_source': 'Test Source',
                'title': 'Test Dataset'
            }
            results = self.classifier.classify_dataset(metadata)

            # Should still return results (fallback to base detection)
            self.assertEqual(len(results), 3)


class TestConvenienceFunctions(unittest.TestCase):
    """Test convenience functions for easy integration."""

    def test_classify_dataset_licensing(self):
        """Test the basic convenience function."""
        metadata = {
            'licence': 'Public domain',
            'cost': 'Free',
            'access_method': 'Direct download'
        }
        results = classify_dataset_licensing(metadata)

        self.assertIsInstance(results, dict)
        self.assertEqual(len(results), 3)
        self.assertIn('licensing', results)
        self.assertIn('pricing', results)
        self.assertIn('access_requirements', results)

    def test_classify_dataset_with_source_rules(self):
        """Test the source-specific convenience function."""
        metadata = {
            'data_source': 'NASA',
            'title': 'NASA Dataset',
            'source_url': 'https://nasa.gov/data'
        }
        results = classify_dataset_with_source_rules(metadata)

        self.assertIsInstance(results, dict)
        self.assertEqual(len(results), 3)
        self.assertEqual(results['licensing'], 'public_domain')
        self.assertEqual(results['pricing'], 'free')


class TestKISSAndSOLIDCompliance(unittest.TestCase):
    """Test KISS and SOLID principle compliance."""

    def test_single_responsibility(self):
        """Test that each detector has a single responsibility."""
        # Each detector should only handle one dimension
        legal_detector = LegalLicensingDetector()
        pricing_detector = PricingDetector()
        access_detector = AccessRequirementsDetector()

        metadata = {
            'licence': 'Creative Commons',
            'cost': 'Free',
            'access_method': 'Registration required'
        }

        # Each should only return one type of classification
        legal_result = legal_detector.detect(metadata)
        pricing_result = pricing_detector.detect(metadata)
        access_result = access_detector.detect(metadata)

        # Check that results are focused on their respective domains
        self.assertIn('cc_by', legal_result.value)
        self.assertEqual(pricing_result.value, 'free')
        self.assertIn('registration', access_result.value)

    def test_open_closed_principle(self):
        """Test that the system can be extended without modification."""
        # Should be able to create new detectors without modifying existing ones

        class CustomDetector:
            @staticmethod
            def detect_custom_licensing(metadata):
                if 'custom_source' in metadata.get('data_source', '').lower():
                    return {
                        'licensing': DetectionResult('custom_licence', 0.9, 'Custom detection', ['custom'])
                    }
                return {}

        # Should be able to add to source-specific classifier
        classifier = SourceSpecificLicensingClassifier()
        classifier.source_detectors.append(CustomDetector.detect_custom_licensing)

        metadata = {'data_source': 'Custom Source', 'title': 'Test'}
        results = classifier.classify_dataset(metadata)

        self.assertEqual(results['licensing'].value, 'custom_licence')

    def test_interface_segregation(self):
        """Test that interfaces are focused and not bloated."""
        # Base detectors should only require the detect method
        detector = LegalLicensingDetector()

        # Should have minimal interface
        required_methods = ['detect']
        available_methods = [method for method in dir(detector) if not method.startswith('_')]

        for method in required_methods:
            self.assertTrue(hasattr(detector, method))

        # Interface should be small and focused
        self.assertLess(len(available_methods), 10)

    def test_dependency_inversion(self):
        """Test that high-level modules don't depend on low-level modules."""
        # LicensingClassifier should work with any detector that implements the interface

        class MockDetector:
            def detect(self, metadata):
                return DetectionResult('mock_value', 0.5, 'Mock detection', ['mock'])

        # Should be able to inject different detectors
        mock_legal = MockDetector()
        mock_pricing = MockDetector()
        mock_access = MockDetector()

        classifier = LicensingClassifier(mock_legal, mock_pricing, mock_access)
        results = classifier.classify_dataset({'title': 'test'})

        # All should use mock values
        for result in results.values():
            self.assertEqual(result.value, 'mock_value')

    def test_kiss_principle_simple_patterns(self):
        """Test that pattern matching is simple and understandable."""
        detector = LegalLicensingDetector()

        # Simple text should work
        simple_metadata = {'licence': 'public domain'}
        result = detector.detect(simple_metadata)
        self.assertEqual(result.value, 'public_domain')

        # Case insensitive
        case_metadata = {'licence': 'PUBLIC DOMAIN'}
        result = detector.detect(case_metadata)
        self.assertEqual(result.value, 'public_domain')

        # Pattern matching should be straightforward
        patterns = detector.LEGAL_PATTERNS['public_domain']
        self.assertTrue(any('public' in pattern for pattern in patterns))


if __name__ == '__main__':
    unittest.main()