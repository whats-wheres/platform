"""
Tests for the format verification system.

Tests the format verification infrastructure, verification strategies,
and integration with the harvesting process.
"""

from django.test import TestCase
from django.utils import timezone
from unittest.mock import Mock, patch, MagicMock
import requests
from datetime import datetime

from datasets.models.normalized_schema import DatasetEndpoint, Dataset
from datasets.utils.format_verifier import (
    VerificationResult, VerificationConfig, BaseFormatVerifier,
    FormatVerifierFactory, verify_endpoint_formats
)
from datasets.utils.verification_strategies import (
    OGCServiceVerifier, DownloadVerifier, APIVerifier
)
from datasets.tasks import verify_endpoint_formats_task
from core.models import DataSource


class MockResponse:
    """Mock HTTP response for testing."""

    def __init__(self, status_code=200, content=b'', headers=None):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}
        self.response_time_ms = 100


class TestVerificationResult(TestCase):
    """Test VerificationResult dataclass."""

    def test_verification_result_creation(self):
        result = VerificationResult(
            success=True,
            verified_formats=['GeoTIFF', 'PNG'],
            error_message=None,
            response_time_ms=150
        )

        self.assertTrue(result.success)
        self.assertEqual(result.verified_formats, ['GeoTIFF', 'PNG'])
        self.assertIsNone(result.error_message)
        self.assertEqual(result.response_time_ms, 150)
        self.assertIsInstance(result.verification_time, datetime)

    def test_verification_result_failure(self):
        result = VerificationResult(
            success=False,
            verified_formats=[],
            error_message="Connection timeout"
        )

        self.assertFalse(result.success)
        self.assertEqual(result.verified_formats, [])
        self.assertEqual(result.error_message, "Connection timeout")


class TestVerificationConfig(TestCase):
    """Test VerificationConfig dataclass."""

    def test_default_config(self):
        config = VerificationConfig()

        self.assertEqual(config.timeout_seconds, 30)
        self.assertEqual(config.max_retries, 3)
        self.assertEqual(config.retry_delay_seconds, 2)
        self.assertTrue(config.follow_redirects)
        self.assertTrue(config.verify_ssl)

    def test_custom_config(self):
        config = VerificationConfig(
            timeout_seconds=60,
            max_retries=5,
            verify_ssl=False
        )

        self.assertEqual(config.timeout_seconds, 60)
        self.assertEqual(config.max_retries, 5)
        self.assertFalse(config.verify_ssl)


class TestOGCServiceVerifier(TestCase):
    """Test OGC service verification."""

    def setUp(self):
        self.verifier = OGCServiceVerifier()
        self.sample_capabilities_xml = '''<?xml version="1.0"?>
        <WMS_Capabilities>
            <Capability>
                <Request>
                    <GetMap>
                        <Format>image/png</Format>
                        <Format>image/jpeg</Format>
                        <Format>image/geotiff</Format>
                    </GetMap>
                </Request>
            </Capability>
        </WMS_Capabilities>'''

    @patch('datasets.utils.verification_strategies.OGCServiceVerifier._safe_request')
    def test_wms_format_verification(self, mock_request):
        # Mock successful capabilities response
        mock_response = MockResponse(
            status_code=200,
            content=self.sample_capabilities_xml.encode(),
            headers={'content-type': 'application/xml'}
        )
        mock_request.return_value = mock_response

        result = self.verifier.verify_formats(
            url='http://example.com/wms',
            claimed_formats=['PNG', 'JPEG', 'GeoTIFF']
        )

        self.assertTrue(result.success)
        self.assertIn('PNG', result.verified_formats)
        self.assertIn('JPEG', result.verified_formats)
        self.assertIn('GeoTIFF', result.verified_formats)

    @patch('datasets.utils.verification_strategies.OGCServiceVerifier._safe_request')
    def test_wms_partial_format_verification(self, mock_request):
        # Mock capabilities response with limited formats
        mock_response = MockResponse(
            status_code=200,
            content=self.sample_capabilities_xml.encode()
        )
        mock_request.return_value = mock_response

        result = self.verifier.verify_formats(
            url='http://example.com/wms',
            claimed_formats=['PNG', 'PDF', 'SVG']  # Only PNG should be verified
        )

        self.assertTrue(result.success)
        self.assertIn('PNG', result.verified_formats)
        self.assertNotIn('PDF', result.verified_formats)
        self.assertNotIn('SVG', result.verified_formats)

    @patch('datasets.utils.verification_strategies.OGCServiceVerifier._safe_request')
    def test_ogc_service_failure(self, mock_request):
        # Mock failed request
        mock_request.return_value = None

        result = self.verifier.verify_formats(
            url='http://example.com/wms',
            claimed_formats=['PNG', 'JPEG']
        )

        self.assertFalse(result.success)
        self.assertEqual(result.verified_formats, [])
        self.assertIn('Failed to get capabilities', result.error_message)


class TestDownloadVerifier(TestCase):
    """Test download endpoint verification."""

    def setUp(self):
        self.verifier = DownloadVerifier()

    @patch('datasets.utils.verification_strategies.DownloadVerifier._safe_request')
    def test_download_content_type_verification(self, mock_request):
        # Mock HEAD response with GeoTIFF content type
        mock_response = MockResponse(
            status_code=200,
            headers={'content-type': 'image/tiff'}
        )
        mock_request.return_value = mock_response

        result = self.verifier.verify_formats(
            url='http://example.com/data.tif',
            claimed_formats=['GeoTIFF']
        )

        self.assertTrue(result.success)
        self.assertIn('GeoTIFF', result.verified_formats)

    @patch('datasets.utils.verification_strategies.DownloadVerifier._safe_request')
    def test_download_signature_verification(self, mock_request):
        # Mock response with PNG signature
        png_signature = b'\\x89PNG\\r\\n\\x1a\\n'
        mock_response = MockResponse(
            status_code=206,  # Partial content
            content=png_signature + b'test data',
            headers={'content-type': 'application/octet-stream'}
        )
        mock_request.return_value = mock_response

        result = self.verifier.verify_formats(
            url='http://example.com/image.png',
            claimed_formats=['PNG']
        )

        self.assertTrue(result.success)
        self.assertIn('PNG', result.verified_formats)


class TestAPIVerifier(TestCase):
    """Test API endpoint verification."""

    def setUp(self):
        self.verifier = APIVerifier()

    @patch('datasets.utils.verification_strategies.APIVerifier._safe_request')
    def test_api_format_parameter_verification(self, mock_request):
        # Mock successful format parameter test
        mock_response = MockResponse(status_code=200)
        mock_request.return_value = mock_response

        result = self.verifier.verify_formats(
            url='http://api.example.com/data',
            claimed_formats=['JSON', 'XML']
        )

        self.assertTrue(result.success)
        # Both formats should be verified since we mock successful responses
        self.assertIn('JSON', result.verified_formats)
        self.assertIn('XML', result.verified_formats)


class TestFormatVerifierFactory(TestCase):
    """Test format verifier factory."""

    def test_create_wms_verifier(self):
        verifier = FormatVerifierFactory.create_verifier('wms')
        self.assertIsInstance(verifier, OGCServiceVerifier)

    def test_create_download_verifier(self):
        verifier = FormatVerifierFactory.create_verifier('download')
        self.assertIsInstance(verifier, DownloadVerifier)

    def test_create_api_verifier(self):
        verifier = FormatVerifierFactory.create_verifier('api')
        self.assertIsInstance(verifier, APIVerifier)

    def test_create_unknown_verifier(self):
        verifier = FormatVerifierFactory.create_verifier('unknown')
        self.assertIsNone(verifier)

    def test_get_supported_methods(self):
        methods = FormatVerifierFactory.get_supported_methods()
        self.assertIn('wms', methods)
        self.assertIn('wfs', methods)
        self.assertIn('download', methods)
        self.assertIn('api', methods)


class TestVerifyEndpointFormats(TestCase):
    """Test main verification entry point."""

    @patch('datasets.utils.format_verifier.FormatVerifierFactory.create_verifier')
    def test_verify_endpoint_formats_success(self, mock_create_verifier):
        # Mock verifier
        mock_verifier = Mock()
        mock_result = VerificationResult(
            success=True,
            verified_formats=['PNG'],
            response_time_ms=100
        )
        mock_verifier.verify_formats.return_value = mock_result
        mock_create_verifier.return_value = mock_verifier

        result = verify_endpoint_formats(
            endpoint_url='http://example.com/wms',
            endpoint_method='wms',
            claimed_formats=['PNG', 'JPEG']
        )

        self.assertTrue(result.success)
        self.assertEqual(result.verified_formats, ['PNG'])

    def test_verify_endpoint_formats_no_verifier(self):
        result = verify_endpoint_formats(
            endpoint_url='http://example.com/unknown',
            endpoint_method='unknown',
            claimed_formats=['PNG']
        )

        self.assertFalse(result.success)
        self.assertIn('No verifier available', result.error_message)


class TestDatasetEndpointModel(TestCase):
    """Test DatasetEndpoint model verification functionality."""

    def setUp(self):
        # Create test data
        self.data_source = DataSource.objects.create(
            name='Test Source',
            description='Test data source',
            source_type='test',
            base_url='http://test.com'
        )

        self.dataset = Dataset.objects.create(
            data_source=self.data_source,
            external_id='test-dataset',
            title='Test Dataset',
            description='Test dataset description'
        )

        self.endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            method='wms',
            url='http://example.com/wms',
            formats_available=['PNG', 'JPEG']
        )

    def test_endpoint_default_verification_status(self):
        self.assertEqual(self.endpoint.verification_status, 'pending')
        self.assertIsNone(self.endpoint.last_verified)
        self.assertEqual(self.endpoint.verification_error, '')
        self.assertEqual(self.endpoint.verified_formats, [])

    def test_update_verification_status_success(self):
        result = VerificationResult(
            success=True,
            verified_formats=['PNG'],
            response_time_ms=150
        )

        self.endpoint.update_verification_status(result)

        self.assertEqual(self.endpoint.verification_status, 'verified')
        self.assertIsNotNone(self.endpoint.last_verified)
        self.assertEqual(self.endpoint.verification_error, '')
        self.assertEqual(self.endpoint.verified_formats, ['PNG'])
        self.assertEqual(self.endpoint.verification_response_time_ms, 150)

    def test_update_verification_status_failure(self):
        result = VerificationResult(
            success=False,
            verified_formats=[],
            error_message='Connection timeout'
        )

        self.endpoint.update_verification_status(result)

        self.assertEqual(self.endpoint.verification_status, 'failed')
        self.assertIsNotNone(self.endpoint.last_verified)
        self.assertEqual(self.endpoint.verification_error, 'Connection timeout')
        self.assertEqual(self.endpoint.verified_formats, [])

    def test_needs_verification_property(self):
        # Default status should need verification
        self.assertTrue(self.endpoint.needs_verification)

        # After successful verification
        self.endpoint.verification_status = 'verified'
        self.assertFalse(self.endpoint.needs_verification)

    def test_verification_age_days_property(self):
        # No verification yet
        self.assertIsNone(self.endpoint.verification_age_days)

        # Set last verified to now
        self.endpoint.last_verified = timezone.now()
        self.endpoint.save()

        age_days = self.endpoint.verification_age_days
        self.assertEqual(age_days, 0)


class TestVerificationTasks(TestCase):
    """Test verification Celery tasks."""

    def setUp(self):
        # Create test data
        self.data_source = DataSource.objects.create(
            name='Test Source',
            description='Test data source',
            source_type='test',
            base_url='http://test.com'
        )

        self.dataset = Dataset.objects.create(
            data_source=self.data_source,
            external_id='test-dataset',
            title='Test Dataset',
            description='Test dataset description'
        )

        self.endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            method='wms',
            url='http://example.com/wms',
            formats_available=['PNG', 'JPEG']
        )

    @patch('datasets.tasks.verify_endpoint_formats')
    def test_verify_endpoint_formats_task(self, mock_verify):
        # Mock successful verification
        mock_result = VerificationResult(
            success=True,
            verified_formats=['PNG'],
            response_time_ms=100
        )
        mock_verify.return_value = mock_result

        # Call task directly (without Celery)
        result = verify_endpoint_formats_task(self.endpoint.id)

        self.assertTrue(result['success'])
        self.assertEqual(result['verified_formats'], ['PNG'])

        # Check endpoint was updated
        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.verification_status, 'verified')

    def test_verify_endpoint_formats_task_not_found(self):
        # Test with non-existent endpoint
        result = verify_endpoint_formats_task(99999)

        self.assertFalse(result['success'])
        self.assertIn('does not exist', result['error_message'])


class TestVerificationIntegration(TestCase):
    """Integration tests for the verification system."""

    @patch('requests.Session.request')
    def test_end_to_end_wms_verification(self, mock_request):
        # Mock WMS capabilities response
        capabilities_xml = '''<?xml version="1.0"?>
        <WMS_Capabilities>
            <Capability>
                <Request>
                    <GetMap>
                        <Format>image/png</Format>
                        <Format>image/jpeg</Format>
                    </GetMap>
                </Request>
            </Capability>
        </WMS_Capabilities>'''

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = capabilities_xml.encode()
        mock_response.headers = {'content-type': 'application/xml'}
        mock_request.return_value = mock_response

        # Test end-to-end verification
        result = verify_endpoint_formats(
            endpoint_url='http://example.com/wms?SERVICE=WMS&REQUEST=GetCapabilities',
            endpoint_method='wms',
            claimed_formats=['PNG', 'JPEG', 'GeoTIFF'],
            config=VerificationConfig(timeout_seconds=10)
        )

        self.assertTrue(result.success)
        self.assertIn('PNG', result.verified_formats)
        self.assertIn('JPEG', result.verified_formats)
        self.assertNotIn('GeoTIFF', result.verified_formats)  # Not in capabilities