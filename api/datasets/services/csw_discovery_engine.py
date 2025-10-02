"""
CSW Discovery Engine

Service for automatically discovering, validating, and managing CSW endpoints.
Integrates with existing DataSource and HarvestJob models for proper database management.
"""
import logging
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import requests
from django.utils import timezone
from django.db import transaction

from core.models import DataSource, HarvestJob, HarvestJobLog
from datasets.models.normalized_schema import ProcessingLog

logger = logging.getLogger(__name__)


class CSWDiscoveryEngine:
    """
    Engine for discovering and validating CSW endpoints across the web

    This service handles:
    - Automated discovery of CSW endpoints through domain scanning
    - Validation of discovered endpoints using existing DataSource model
    - Integration with HarvestJob for operation tracking
    - Quality assessment using existing logging infrastructure
    """

    # Common CSW endpoint patterns found in geoportals
    COMMON_CSW_PATHS = [
        '/csw',
        '/geonetwork/srv/en/csw',
        '/geonetwork/srv/eng/csw',
        '/geonetwork/csw',
        '/catalogue/csw',
        '/catalog/csw',
        '/services/csw',
        '/ogc/csw',
        '/ows/csw',
        '/wfs',  # Sometimes CSW is mixed with WFS
        '/geoserver/csw',
        '/mapserver/csw',
        '/arcgis/services/CSWServer',
        '/geoportal/csw',
        '/inspire/csw',
        '/metadata/csw'
    ]

    # Known geoportal domains to prioritise
    HIGH_PRIORITY_DOMAINS = [
        'inspire.ec.europa.eu',
        'geoportal.org',
        'geonetwork.org',
        'data.gov.uk',
        'metadata.gov.ie',
        'inspire-geoportal.eu',
        'eea.europa.eu',
        'eurostat.ec.europa.eu'
    ]

    # CSW detection patterns in HTML and XML
    CSW_INDICATORS = [
        r'csw["\']?\s*:',
        r'catalog.*service.*web',
        r'getCapabilities.*csw',
        r'ogc.*csw',
        r'csw.*2\.0\.2',
        r'geonetwork.*csw',
        r'inspire.*csw'
    ]

    def __init__(self, max_workers: int = 5, timeout_seconds: int = 30):
        """
        Initialize CSW Discovery Engine

        Args:
            max_workers: Maximum concurrent workers for discovery
            timeout_seconds: Request timeout in seconds
        """
        self.max_workers = max_workers
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform-CSWDiscovery/1.0',
            'Accept': 'application/xml, text/xml, application/json, text/html'
        })

    def discover_domain_csw_endpoints(self, domain: str, deep_scan: bool = False) -> List[DataSource]:
        """
        Discover CSW endpoints for a specific domain

        Args:
            domain: Domain to scan for CSW endpoints
            deep_scan: Whether to perform deep scanning beyond common paths

        Returns:
            List of discovered and validated CSW DataSource objects
        """
        logger.info(f"Discovering CSW endpoints for domain: {domain}")

        # Create HarvestJob to track this discovery operation
        harvest_job = HarvestJob.objects.create(
            data_source=None,  # This is a discovery operation, not tied to specific source
            status='RUNNING',
            started_at=timezone.now(),
            harvest_config={
                'operation_type': 'csw_discovery',
                'domain': domain,
                'deep_scan': deep_scan
            }
        )

        try:
            discovered_endpoints = []

            # Ensure domain has protocol
            if not domain.startswith(('http://', 'https://')):
                base_urls = [f'https://{domain}', f'http://{domain}']
            else:
                base_urls = [domain]

            for base_url in base_urls:
                try:
                    # Try common CSW paths
                    endpoints = self._scan_common_paths(base_url, harvest_job)
                    discovered_endpoints.extend(endpoints)

                    if deep_scan:
                        # Perform deep scan by analyzing site content
                        deep_endpoints = self._deep_scan_domain(base_url, harvest_job)
                        discovered_endpoints.extend(deep_endpoints)

                    # If we found endpoints with https, skip http
                    if discovered_endpoints and base_url.startswith('https'):
                        break

                except Exception as e:
                    self._log_to_harvest_job(harvest_job, 'ERROR', f"Error scanning {base_url}: {e}")
                    continue

            # Remove duplicates and validate
            unique_endpoints = self._deduplicate_endpoints(discovered_endpoints)
            validated_endpoints = self._bulk_validate_endpoints(unique_endpoints, harvest_job)

            # Update harvest job with results
            harvest_job.status = 'COMPLETED'
            harvest_job.completed_at = timezone.now()
            harvest_job.records_processed = len(unique_endpoints)
            harvest_job.records_created = len(validated_endpoints)
            harvest_job.save()

            self._log_to_harvest_job(harvest_job, 'INFO',
                f"Discovered {len(validated_endpoints)} valid CSW endpoints for {domain}")

            logger.info(f"Discovered {len(validated_endpoints)} valid CSW endpoints for {domain}")
            return validated_endpoints

        except Exception as e:
            # Mark harvest job as failed
            harvest_job.status = 'FAILED'
            harvest_job.completed_at = timezone.now()
            harvest_job.error_message = str(e)
            harvest_job.save()

            self._log_to_harvest_job(harvest_job, 'ERROR', f"Discovery failed for {domain}: {e}")
            logger.error(f"Discovery failed for {domain}: {e}")
            return []

    def discover_geoportal_networks(self, country_codes: Optional[List[str]] = None) -> List[DataSource]:
        """
        Discover CSW endpoints from known geoportal networks

        Args:
            country_codes: Optional list of ISO country codes to focus on

        Returns:
            List of discovered CSW DataSource objects
        """
        logger.info("Discovering CSW endpoints from known geoportal networks")

        # Create tracking job
        harvest_job = HarvestJob.objects.create(
            data_source=None,
            status='RUNNING',
            started_at=timezone.now(),
            harvest_config={
                'operation_type': 'geoportal_network_discovery',
                'country_codes': country_codes or []
            }
        )

        try:
            all_discovered = []

            # Discover from high-priority domains
            for domain in self.HIGH_PRIORITY_DOMAINS:
                try:
                    endpoints = self.discover_domain_csw_endpoints(domain, deep_scan=False)
                    all_discovered.extend(endpoints)
                    self._log_to_harvest_job(harvest_job, 'INFO',
                        f"Found {len(endpoints)} endpoints from {domain}")
                except Exception as e:
                    self._log_to_harvest_job(harvest_job, 'ERROR',
                        f"Failed to scan {domain}: {e}")
                    continue

            # Update job status
            harvest_job.status = 'COMPLETED'
            harvest_job.completed_at = timezone.now()
            harvest_job.records_created = len(all_discovered)
            harvest_job.save()

            return all_discovered

        except Exception as e:
            harvest_job.status = 'FAILED'
            harvest_job.completed_at = timezone.now()
            harvest_job.error_message = str(e)
            harvest_job.save()
            logger.error(f"Geoportal network discovery failed: {e}")
            return []

    def validate_endpoint(self, endpoint_url: str) -> Optional[Dict]:
        """
        Validate a single CSW endpoint

        Args:
            endpoint_url: URL of the CSW endpoint to validate

        Returns:
            Validation results dictionary or None if invalid
        """
        try:
            logger.debug(f"Validating CSW endpoint: {endpoint_url}")

            # Try GetCapabilities request
            capabilities_url = self._build_capabilities_url(endpoint_url)
            response = self.session.get(capabilities_url, timeout=self.timeout_seconds)

            if response.status_code != 200:
                return None

            # Parse capabilities XML
            try:
                root = ET.fromstring(response.content)

                # Check for CSW namespace and version
                csw_version = self._extract_csw_version(root)
                if not csw_version:
                    return None

                # Extract service metadata
                metadata = self._extract_service_metadata(root, endpoint_url)
                metadata['csw_version'] = csw_version
                metadata['status'] = 'valid'
                metadata['validated_at'] = timezone.now()

                return metadata

            except ET.ParseError:
                return None

        except Exception as e:
            logger.debug(f"Validation failed for {endpoint_url}: {e}")
            return None

    def bulk_discovery_task(self, domains: List[str], quality_threshold: int = 50) -> Dict[str, int]:
        """
        Perform bulk discovery across multiple domains

        Args:
            domains: List of domains to scan
            quality_threshold: Minimum quality score for acceptance

        Returns:
            Summary statistics of the discovery operation
        """
        logger.info(f"Starting bulk discovery for {len(domains)} domains")

        # Create master tracking job
        master_job = HarvestJob.objects.create(
            data_source=None,
            status='RUNNING',
            started_at=timezone.now(),
            harvest_config={
                'operation_type': 'bulk_csw_discovery',
                'domains': domains,
                'quality_threshold': quality_threshold
            }
        )

        stats = {
            'domains_processed': 0,
            'endpoints_discovered': 0,
            'endpoints_validated': 0,
            'errors': 0
        }

        try:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                # Submit discovery tasks
                future_to_domain = {
                    executor.submit(self.discover_domain_csw_endpoints, domain, False): domain
                    for domain in domains
                }

                # Process results as they complete
                for future in as_completed(future_to_domain):
                    domain = future_to_domain[future]
                    stats['domains_processed'] += 1

                    try:
                        endpoints = future.result()
                        stats['endpoints_discovered'] += len(endpoints)

                        # Filter by quality threshold if specified
                        if quality_threshold > 0:
                            high_quality_endpoints = [
                                ep for ep in endpoints
                                if self._calculate_quality_score(ep) >= quality_threshold
                            ]
                            stats['endpoints_validated'] += len(high_quality_endpoints)
                        else:
                            stats['endpoints_validated'] += len(endpoints)

                        self._log_to_harvest_job(master_job, 'INFO',
                            f"Domain {domain}: {len(endpoints)} endpoints discovered")

                    except Exception as e:
                        stats['errors'] += 1
                        self._log_to_harvest_job(master_job, 'ERROR',
                            f"Failed to process {domain}: {e}")

            # Update master job
            master_job.status = 'COMPLETED'
            master_job.completed_at = timezone.now()
            master_job.records_processed = stats['domains_processed']
            master_job.records_created = stats['endpoints_validated']
            master_job.records_failed = stats['errors']
            master_job.save()

            logger.info(f"Bulk discovery completed: {stats}")
            return stats

        except Exception as e:
            master_job.status = 'FAILED'
            master_job.completed_at = timezone.now()
            master_job.error_message = str(e)
            master_job.save()

            logger.error(f"Bulk discovery failed: {e}")
            stats['errors'] += 1
            return stats

    def _scan_common_paths(self, base_url: str, harvest_job: HarvestJob) -> List[str]:
        """Scan common CSW paths for a domain"""
        endpoints = []

        for path in self.COMMON_CSW_PATHS:
            full_url = urljoin(base_url, path)

            try:
                response = self.session.get(full_url, timeout=self.timeout_seconds)

                if response.status_code == 200:
                    # Check if response contains CSW indicators
                    if self._contains_csw_indicators(response.text):
                        endpoints.append(full_url)
                        self._log_to_harvest_job(harvest_job, 'DEBUG',
                            f"Found potential CSW endpoint: {full_url}")

            except Exception as e:
                # Don't log every failed attempt, too noisy
                continue

        return endpoints

    def _deep_scan_domain(self, base_url: str, harvest_job: HarvestJob) -> List[str]:
        """Perform deep scan of domain content for CSW references"""
        endpoints = []

        try:
            # Get main page
            response = self.session.get(base_url, timeout=self.timeout_seconds)

            if response.status_code == 200:
                # Look for CSW links in content
                csw_links = re.findall(
                    r'(?:href=|src=|url=)["\']([^"\']*csw[^"\']*)["\']',
                    response.text,
                    re.IGNORECASE
                )

                for link in csw_links:
                    full_url = urljoin(base_url, link)
                    if self._is_valid_csw_url(full_url):
                        endpoints.append(full_url)

        except Exception as e:
            self._log_to_harvest_job(harvest_job, 'DEBUG',
                f"Deep scan failed for {base_url}: {e}")

        return endpoints

    def _deduplicate_endpoints(self, endpoints: List[str]) -> List[str]:
        """Remove duplicate endpoints and normalize URLs"""
        seen = set()
        unique_endpoints = []

        for endpoint in endpoints:
            # Normalize URL
            normalized = endpoint.lower().rstrip('/')

            if normalized not in seen:
                seen.add(normalized)
                unique_endpoints.append(endpoint)

        return unique_endpoints

    def _bulk_validate_endpoints(self, endpoints: List[str], harvest_job: HarvestJob) -> List[DataSource]:
        """Validate multiple endpoints and create DataSource objects for valid ones"""
        valid_data_sources = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit validation tasks
            future_to_endpoint = {
                executor.submit(self.validate_endpoint, endpoint): endpoint
                for endpoint in endpoints
            }

            # Process results
            for future in as_completed(future_to_endpoint):
                endpoint = future_to_endpoint[future]

                try:
                    validation_result = future.result()

                    if validation_result:
                        # Create or get existing DataSource
                        data_source = self._create_or_update_data_source(endpoint, validation_result)
                        if data_source:
                            valid_data_sources.append(data_source)
                            self._log_to_harvest_job(harvest_job, 'INFO',
                                f"Validated and stored CSW endpoint: {endpoint}")

                except Exception as e:
                    self._log_to_harvest_job(harvest_job, 'ERROR',
                        f"Validation failed for {endpoint}: {e}")

        return valid_data_sources

    def _create_or_update_data_source(self, endpoint_url: str, validation_result: Dict) -> Optional[DataSource]:
        """Create or update DataSource object for validated CSW endpoint"""
        try:
            with transaction.atomic():
                # Check if DataSource already exists
                existing = DataSource.objects.filter(
                    base_url=endpoint_url,
                    source_type='CSW'
                ).first()

                if existing:
                    # Update existing
                    existing.description = validation_result.get('description', existing.description)
                    existing.is_active = True
                    existing.last_harvested = timezone.now()
                    existing.save()
                    return existing
                else:
                    # Create new DataSource
                    parsed_url = urlparse(endpoint_url)
                    domain = parsed_url.netloc

                    data_source = DataSource.objects.create(
                        name=validation_result.get('title', f"CSW Service - {domain}"),
                        description=validation_result.get('description', f"CSW endpoint discovered at {domain}"),
                        source_type='CSW',
                        base_url=endpoint_url,
                        is_active=True,
                        harvest_frequency=timedelta(days=1)  # Default daily harvesting
                    )

                    # Log creation
                    ProcessingLog.objects.create(
                        operation='csw_discovery',
                        message=f"Created new CSW DataSource: {data_source.name} ({endpoint_url})"
                    )

                    return data_source

        except Exception as e:
            logger.error(f"Failed to create/update DataSource for {endpoint_url}: {e}")
            return None

    def _log_to_harvest_job(self, harvest_job: HarvestJob, level: str, message: str):
        """Log message to HarvestJob logging system"""
        try:
            HarvestJobLog.objects.create(
                harvest_job=harvest_job,
                level=level,
                message=message
            )
        except Exception as e:
            logger.warning(f"Failed to log to harvest job: {e}")

    def _contains_csw_indicators(self, content: str) -> bool:
        """Check if content contains CSW indicators"""
        for pattern in self.CSW_INDICATORS:
            if re.search(pattern, content, re.IGNORECASE):
                return True
        return False

    def _is_valid_csw_url(self, url: str) -> bool:
        """Basic validation of CSW URL format"""
        try:
            parsed = urlparse(url)
            return bool(parsed.scheme and parsed.netloc)
        except:
            return False

    def _build_capabilities_url(self, endpoint_url: str) -> str:
        """Build GetCapabilities URL for CSW endpoint"""
        separator = '&' if '?' in endpoint_url else '?'
        return f"{endpoint_url}{separator}service=CSW&version=2.0.2&request=GetCapabilities"

    def _extract_csw_version(self, root: ET.Element) -> Optional[str]:
        """Extract CSW version from capabilities XML"""
        # Common version attributes and elements
        version_attrs = ['version', 'serviceVersion']

        for attr in version_attrs:
            if attr in root.attrib:
                version = root.attrib[attr]
                if '2.0.2' in version or '2.0' in version:
                    return version

        return None

    def _extract_service_metadata(self, root: ET.Element, endpoint_url: str) -> Dict:
        """Extract service metadata from capabilities XML"""
        metadata = {
            'endpoint_url': endpoint_url,
            'title': '',
            'description': '',
            'keywords': [],
            'contact_info': {}
        }

        # Try to extract title and abstract
        for elem in root.iter():
            if elem.tag.endswith('Title') and elem.text:
                metadata['title'] = elem.text.strip()
            elif elem.tag.endswith('Abstract') and elem.text:
                metadata['description'] = elem.text.strip()
            elif elem.tag.endswith('Keyword') and elem.text:
                metadata['keywords'].append(elem.text.strip())

        return metadata

    def _calculate_quality_score(self, data_source: DataSource) -> int:
        """Calculate quality score for a CSW data source (0-100)"""
        score = 0

        # Base score for being active and validated
        if data_source.is_active:
            score += 30

        # Score based on name quality
        if data_source.name and len(data_source.name.strip()) > 10:
            score += 20

        # Score based on description
        if data_source.description and len(data_source.description.strip()) > 50:
            score += 20

        # Score based on URL structure (https, well-formed)
        if data_source.base_url.startswith('https://'):
            score += 15
        elif data_source.base_url.startswith('http://'):
            score += 5

        # Score based on domain reputation
        parsed_url = urlparse(data_source.base_url)
        domain = parsed_url.netloc.lower()

        if any(priority_domain in domain for priority_domain in self.HIGH_PRIORITY_DOMAINS):
            score += 15

        return min(score, 100)  # Cap at 100