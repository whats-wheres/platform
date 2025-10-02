"""
Format Verification Strategies

Specific implementations for verifying formats on different types of endpoints.
"""

import xml.etree.ElementTree as ET
import json
import logging
import mimetypes
from typing import List, Dict, Any, Optional, Set
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse

from .format_verifier import BaseFormatVerifier, VerificationResult, FormatVerifierFactory

logger = logging.getLogger(__name__)


class OGCServiceVerifier(BaseFormatVerifier):
    """Verifier for OGC web services (WMS, WFS, WCS)."""

    # Common OGC namespaces
    OGC_NAMESPACES = {
        'wms': 'http://www.opengis.net/wms',
        'wfs': 'http://www.opengis.net/wfs',
        'wcs': 'http://www.opengis.net/wcs',
        'ows': 'http://www.opengis.net/ows',
        'xlink': 'http://www.w3.org/1999/xlink'
    }

    def verify_formats(self, url: str, claimed_formats: List[str],
                      layer_name: Optional[str] = None) -> VerificationResult:
        """Verify formats by parsing GetCapabilities response."""
        try:
            # Construct GetCapabilities URL
            capabilities_url = self._build_capabilities_url(url)

            # Request capabilities
            response = self._safe_request('GET', capabilities_url)
            if not response or response.status_code != 200:
                return VerificationResult(
                    success=False,
                    verified_formats=[],
                    error_message=f"Failed to get capabilities: {response.status_code if response else 'No response'}"
                )

            # Parse capabilities XML
            try:
                root = ET.fromstring(response.content)
            except ET.ParseError as e:
                return VerificationResult(
                    success=False,
                    verified_formats=[],
                    error_message=f"Invalid capabilities XML: {e}"
                )

            # Extract supported formats based on service type
            service_type = self._detect_service_type(capabilities_url, root)
            supported_formats = self._extract_formats_from_capabilities(root, service_type, layer_name)

            # Normalize and compare with claimed formats
            verified_formats = []
            for claimed in claimed_formats:
                normalized_claimed = self._normalize_format_name(claimed)
                for supported in supported_formats:
                    normalized_supported = self._normalize_format_name(supported)
                    if normalized_claimed.lower() == normalized_supported.lower():
                        verified_formats.append(normalized_claimed)
                        break

            return VerificationResult(
                success=True,
                verified_formats=verified_formats,
                response_time_ms=getattr(response, 'response_time_ms', None)
            )

        except Exception as e:
            return VerificationResult(
                success=False,
                verified_formats=[],
                error_message=f"OGC verification error: {str(e)}"
            )

    def _build_capabilities_url(self, base_url: str) -> str:
        """Build GetCapabilities URL from base URL."""
        parsed = urlparse(base_url)
        query_params = parse_qs(parsed.query)

        # Add GetCapabilities parameters
        query_params.update({
            'SERVICE': ['WMS'],  # Default to WMS, will be corrected based on response
            'REQUEST': ['GetCapabilities'],
            'VERSION': ['1.3.0']
        })

        # Rebuild URL
        new_query = urlencode(query_params, doseq=True)
        return urlunparse((
            parsed.scheme, parsed.netloc, parsed.path,
            parsed.params, new_query, parsed.fragment
        ))

    def _detect_service_type(self, url: str, root: ET.Element) -> str:
        """Detect service type from URL or capabilities root element."""
        url_lower = url.lower()

        if 'wfs' in url_lower or root.tag.endswith('WFS_Capabilities'):
            return 'wfs'
        elif 'wcs' in url_lower or root.tag.endswith('WCS_Capabilities'):
            return 'wcs'
        else:
            return 'wms'  # Default to WMS

    def _extract_formats_from_capabilities(self, root: ET.Element, service_type: str,
                                         layer_name: Optional[str] = None) -> List[str]:
        """Extract supported formats from capabilities XML."""
        formats = set()

        try:
            if service_type == 'wms':
                formats.update(self._extract_wms_formats(root))
            elif service_type == 'wfs':
                formats.update(self._extract_wfs_formats(root))
            elif service_type == 'wcs':
                formats.update(self._extract_wcs_formats(root))
        except Exception as e:
            logger.warning(f"Error extracting {service_type} formats: {e}")

        return list(formats)

    def _extract_wms_formats(self, root: ET.Element) -> Set[str]:
        """Extract supported image formats from WMS capabilities."""
        formats = set()

        # Look for GetMap operation formats
        for format_elem in root.findall('.//Format', self.OGC_NAMESPACES):
            if format_elem.text:
                formats.add(format_elem.text.strip())

        # Also check in Capability/Request/GetMap/Format
        for format_elem in root.findall('.//GetMap/Format', self.OGC_NAMESPACES):
            if format_elem.text:
                formats.add(format_elem.text.strip())

        return formats

    def _extract_wfs_formats(self, root: ET.Element) -> Set[str]:
        """Extract supported output formats from WFS capabilities."""
        formats = set()

        # Look for GetFeature operation output formats
        for format_elem in root.findall('.//wfs:GetFeature//ows:Parameter[@name="outputFormat"]//ows:Value', self.OGC_NAMESPACES):
            if format_elem.text:
                formats.add(format_elem.text.strip())

        return formats

    def _extract_wcs_formats(self, root: ET.Element) -> Set[str]:
        """Extract supported formats from WCS capabilities."""
        formats = set()

        # Look for GetCoverage operation formats
        for format_elem in root.findall('.//wcs:GetCoverage//ows:Parameter[@name="format"]//ows:Value', self.OGC_NAMESPACES):
            if format_elem.text:
                formats.add(format_elem.text.strip())

        return formats


class DownloadVerifier(BaseFormatVerifier):
    """Verifier for direct download endpoints."""

    def verify_formats(self, url: str, claimed_formats: List[str],
                      layer_name: Optional[str] = None) -> VerificationResult:
        """Verify formats by checking HTTP headers and content."""
        try:
            # First try HEAD request to get content type without downloading
            response = self._safe_request('HEAD', url)

            if not response or response.status_code not in [200, 206]:
                # If HEAD fails, try GET with range header for first few bytes
                headers = {'Range': 'bytes=0-1023'}  # First 1KB
                response = self._safe_request('GET', url, headers=headers)

                if not response or response.status_code not in [200, 206]:
                    return VerificationResult(
                        success=False,
                        verified_formats=[],
                        error_message=f"Failed to access URL: {response.status_code if response else 'No response'}"
                    )

            # Extract content type
            content_type = self._extract_content_type(response)
            verified_formats = []

            if content_type:
                # Map content type to format name
                format_from_content_type = self._content_type_to_format(content_type)

                # Check if any claimed formats match the detected content type
                for claimed in claimed_formats:
                    normalized_claimed = self._normalize_format_name(claimed)
                    if (format_from_content_type and
                        normalized_claimed.lower() == format_from_content_type.lower()):
                        verified_formats.append(normalized_claimed)

            # If we have partial content, try to verify format signatures
            if hasattr(response, 'content') and response.content:
                signature_formats = self._check_format_signatures(response.content)
                for claimed in claimed_formats:
                    normalized_claimed = self._normalize_format_name(claimed)
                    for sig_format in signature_formats:
                        if normalized_claimed.lower() == sig_format.lower():
                            if normalized_claimed not in verified_formats:
                                verified_formats.append(normalized_claimed)

            return VerificationResult(
                success=True,
                verified_formats=verified_formats,
                response_time_ms=getattr(response, 'response_time_ms', None)
            )

        except Exception as e:
            return VerificationResult(
                success=False,
                verified_formats=[],
                error_message=f"Download verification error: {str(e)}"
            )

    def _content_type_to_format(self, content_type: str) -> Optional[str]:
        """Map MIME content type to format name."""
        content_type_mapping = {
            'image/tiff': 'GeoTIFF',
            'image/geotiff': 'GeoTIFF',
            'image/png': 'PNG',
            'image/jpeg': 'JPEG',
            'application/zip': 'ZIP',
            'application/json': 'JSON',
            'application/geo+json': 'GeoJSON',
            'application/x-shapefile': 'Shapefile',
            'application/vnd.google-earth.kml+xml': 'KML',
            'application/gml+xml': 'GML',
            'application/x-hdf': 'HDF',
            'application/x-netcdf': 'NetCDF',
            'text/csv': 'CSV',
            'text/xml': 'XML',
            'text/plain': 'TXT'
        }

        return content_type_mapping.get(content_type)

    def _check_format_signatures(self, content: bytes) -> List[str]:
        """Check file format signatures in binary content."""
        signatures = []

        if len(content) < 4:
            return signatures

        # Common file signatures
        if content.startswith(b'II*\x00') or content.startswith(b'MM\x00*'):
            signatures.append('GeoTIFF')
        elif content.startswith(b'\x89PNG'):
            signatures.append('PNG')
        elif content.startswith(b'\xff\xd8\xff'):
            signatures.append('JPEG')
        elif content.startswith(b'PK'):
            signatures.append('ZIP')
        elif content.startswith(b'<?xml') or content.startswith(b'<'):
            signatures.append('XML')
        elif content.startswith(b'\x89HDF'):
            signatures.append('HDF')
        elif content.startswith(b'CDF'):
            signatures.append('NetCDF')

        return signatures


class APIVerifier(BaseFormatVerifier):
    """Verifier for REST API endpoints."""

    def verify_formats(self, url: str, claimed_formats: List[str],
                      layer_name: Optional[str] = None) -> VerificationResult:
        """Verify formats by testing API format parameters."""
        verified_formats = []

        try:
            # Test each claimed format
            for format_name in claimed_formats:
                if self._test_format_endpoint(url, format_name):
                    verified_formats.append(format_name)

            return VerificationResult(
                success=True,
                verified_formats=verified_formats
            )

        except Exception as e:
            return VerificationResult(
                success=False,
                verified_formats=[],
                error_message=f"API verification error: {str(e)}"
            )

    def _test_format_endpoint(self, base_url: str, format_name: str) -> bool:
        """Test if API supports a specific format."""
        # Common format parameter patterns
        format_patterns = [
            ('format', format_name.lower()),
            ('f', format_name.lower()),
            ('output', format_name.lower()),
            ('outputFormat', format_name.lower())
        ]

        # Common format extensions
        extension_mapping = {
            'JSON': 'json',
            'GeoJSON': 'geojson',
            'XML': 'xml',
            'CSV': 'csv',
            'KML': 'kml'
        }

        # Try format parameter
        for param_name, param_value in format_patterns:
            test_url = f"{base_url}?{param_name}={param_value}"
            response = self._safe_request('HEAD', test_url)
            if response and response.status_code == 200:
                return True

        # Try extension-based URLs
        extension = extension_mapping.get(format_name.upper())
        if extension:
            # Try appending extension to URL
            test_url = f"{base_url}.{extension}"
            response = self._safe_request('HEAD', test_url)
            if response and response.status_code == 200:
                return True

        return False


# Register verifiers with the factory
FormatVerifierFactory.register_verifier('wms', OGCServiceVerifier)
FormatVerifierFactory.register_verifier('wfs', OGCServiceVerifier)
FormatVerifierFactory.register_verifier('wcs', OGCServiceVerifier)
FormatVerifierFactory.register_verifier('wmts', OGCServiceVerifier)
FormatVerifierFactory.register_verifier('download', DownloadVerifier)
FormatVerifierFactory.register_verifier('api', APIVerifier)
FormatVerifierFactory.register_verifier('ogcapi', APIVerifier)