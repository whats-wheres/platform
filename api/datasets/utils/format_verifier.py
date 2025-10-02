"""
Format Verification System

Base classes and utilities for verifying that dataset endpoints actually provide
the formats they claim to support.
"""

import logging
import requests
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse, urljoin
import time

logger = logging.getLogger(__name__)


@dataclass
class VerificationResult:
    """Result of format verification for an endpoint."""
    success: bool
    verified_formats: List[str]
    error_message: Optional[str] = None
    verification_time: Optional[datetime] = None
    response_time_ms: Optional[int] = None

    def __post_init__(self):
        if self.verification_time is None:
            self.verification_time = datetime.utcnow()


@dataclass
class VerificationConfig:
    """Configuration for format verification."""
    timeout_seconds: int = 30
    max_retries: int = 3
    retry_delay_seconds: int = 2
    user_agent: str = "GISDataPlatform-FormatVerifier/1.0"
    max_file_size_mb: int = 10
    follow_redirects: bool = True
    verify_ssl: bool = True


class BaseFormatVerifier(ABC):
    """Abstract base class for format verification strategies."""

    def __init__(self, config: Optional[VerificationConfig] = None):
        self.config = config or VerificationConfig()
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        """Create a configured requests session."""
        session = requests.Session()
        session.headers.update({
            'User-Agent': self.config.user_agent,
            'Accept': '*/*'
        })

        # Configure retries
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=self.config.retry_delay_seconds,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST"]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        return session

    @abstractmethod
    def verify_formats(self, url: str, claimed_formats: List[str],
                      layer_name: Optional[str] = None) -> VerificationResult:
        """
        Verify that the endpoint actually supports the claimed formats.

        Args:
            url: The endpoint URL to verify
            claimed_formats: List of formats the endpoint claims to support
            layer_name: Optional layer name for services that support multiple layers

        Returns:
            VerificationResult with verification outcome
        """
        pass

    def _safe_request(self, method: str, url: str, **kwargs) -> Optional[requests.Response]:
        """Make a safe HTTP request with error handling."""
        try:
            kwargs.setdefault('timeout', self.config.timeout_seconds)
            kwargs.setdefault('verify', self.config.verify_ssl)
            kwargs.setdefault('allow_redirects', self.config.follow_redirects)

            start_time = time.time()
            response = self.session.request(method, url, **kwargs)
            response_time = int((time.time() - start_time) * 1000)

            # Add response time to response object for tracking
            response.response_time_ms = response_time

            return response

        except requests.exceptions.RequestException as e:
            logger.warning(f"Request failed for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error requesting {url}: {e}")
            return None

    def _extract_content_type(self, response: requests.Response) -> Optional[str]:
        """Extract and normalize content type from response."""
        content_type = response.headers.get('content-type', '')
        # Remove charset and other parameters
        return content_type.split(';')[0].strip().lower()

    def _normalize_format_name(self, format_name: str) -> str:
        """Normalize format name for comparison."""
        # Use the same normalizer as the main system
        from datasets.utils.format_normalizer import normalize_format_name
        return normalize_format_name(format_name)


class FormatVerifierFactory:
    """Factory for creating appropriate format verifiers based on endpoint method."""

    _verifiers: Dict[str, type] = {}

    @classmethod
    def register_verifier(cls, method: str, verifier_class: type):
        """Register a verifier class for a specific endpoint method."""
        cls._verifiers[method.lower()] = verifier_class

    @classmethod
    def create_verifier(cls, method: str, config: Optional[VerificationConfig] = None) -> Optional[BaseFormatVerifier]:
        """Create a verifier instance for the given endpoint method."""
        verifier_class = cls._verifiers.get(method.lower())
        if verifier_class:
            return verifier_class(config)
        return None

    @classmethod
    def get_supported_methods(cls) -> List[str]:
        """Get list of endpoint methods that have registered verifiers."""
        return list(cls._verifiers.keys())


def verify_endpoint_formats(endpoint_url: str, endpoint_method: str,
                           claimed_formats: List[str], layer_name: Optional[str] = None,
                           config: Optional[VerificationConfig] = None) -> VerificationResult:
    """
    Main entry point for verifying endpoint formats.

    Args:
        endpoint_url: URL of the endpoint to verify
        endpoint_method: Method type (wms, wfs, download, etc.)
        claimed_formats: List of formats the endpoint claims to support
        layer_name: Optional layer name for services
        config: Optional verification configuration

    Returns:
        VerificationResult with verification outcome
    """
    # Import verification strategies only when needed to avoid circular imports
    try:
        from . import verification_strategies
    except ImportError:
        pass

    verifier = FormatVerifierFactory.create_verifier(endpoint_method, config)

    if not verifier:
        return VerificationResult(
            success=False,
            verified_formats=[],
            error_message=f"No verifier available for method: {endpoint_method}"
        )

    try:
        return verifier.verify_formats(endpoint_url, claimed_formats, layer_name)
    except Exception as e:
        logger.exception(f"Format verification failed for {endpoint_url}: {e}")
        return VerificationResult(
            success=False,
            verified_formats=[],
            error_message=f"Verification error: {str(e)}"
        )