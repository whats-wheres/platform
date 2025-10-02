"""
Source-specific licensing detection rules for major data providers.

This module extends the base licensing detection system with specialized rules
for known data sources, providing more accurate classification based on
source-specific patterns and policies.

Following KISS and SOLID principles:
- Each source detector is a separate class with single responsibility
- Easy to extend with new sources without modifying existing code
- Configuration-driven for easy maintenance
"""

import logging
from typing import Dict, Any, Optional
from .licensing_detection import (
    LegalLicensingDetector, PricingDetector, AccessRequirementsDetector,
    LicensingClassifier, DetectionResult
)

logger = logging.getLogger(__name__)


class OrdnanceSurveyDetector:
    """
    Specialized detector for Ordnance Survey (UK) datasets.

    OS data typically follows consistent patterns:
    - Legal: Open Government Licence
    - Pricing: Free for most open data, paid for premium products
    - Access: Registration required for most products
    """

    @staticmethod
    def detect_os_licensing(metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """Detect licensing for Ordnance Survey datasets."""
        logger.debug("Applying OS-specific detection rules")

        # Check if this is definitely an OS dataset
        source_text = str(metadata.get('data_source', '')).lower()
        provider_text = str(metadata.get('provider', '')).lower()
        source_url = str(metadata.get('source_url', '')).lower()

        is_os_source = any([
            'ordnance survey' in source_text,
            'ordnance survey' in provider_text,
            'os.uk' in source_url,
            'ordnancesurvey.co.uk' in source_url
        ])

        if not is_os_source:
            return {}

        title = str(metadata.get('title', '')).lower()
        description = str(metadata.get('description', '')).lower()

        # OS Licensing patterns
        licensing = 'open_government'  # Default for OS
        pricing = 'free'  # Most OS open data is free
        access_requirements = 'registration'  # Most OS data requires registration

        # Check for premium/commercial products
        premium_indicators = [
            'mastermap', 'addressbase', 'points of interest', 'building heights',
            'premium', 'commercial', 'plus', 'advanced'
        ]

        if any(indicator in title or indicator in description for indicator in premium_indicators):
            pricing = 'paid'
            access_requirements = 'approval'  # Premium products often need approval

        # Check for completely open products
        open_indicators = [
            'boundary-line', 'strategi', 'district borough unitary',
            'open data', 'opendata'
        ]

        if any(indicator in title or indicator in description for indicator in open_indicators):
            access_requirements = 'none'  # Some OS open data has no registration

        return {
            'licensing': DetectionResult(
                value=licensing,
                confidence=0.9,
                reasoning='Ordnance Survey data source detected - using OS policy rules',
                patterns_matched=['os_source']
            ),
            'pricing': DetectionResult(
                value=pricing,
                confidence=0.8,
                reasoning=f'OS pricing model: {pricing} based on product analysis',
                patterns_matched=['os_product_analysis']
            ),
            'access_requirements': DetectionResult(
                value=access_requirements,
                confidence=0.8,
                reasoning=f'OS access: {access_requirements} based on product type',
                patterns_matched=['os_access_policy']
            )
        }


class USGSDetector:
    """
    Specialized detector for USGS (United States Geological Survey) datasets.

    USGS data typically follows consistent patterns:
    - Legal: Public Domain (US Government)
    - Pricing: Free
    - Access: No registration required
    """

    @staticmethod
    def detect_usgs_licensing(metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """Detect licensing for USGS datasets."""
        logger.debug("Applying USGS-specific detection rules")

        # Check if this is definitely a USGS dataset
        source_text = str(metadata.get('data_source', '')).lower()
        provider_text = str(metadata.get('provider', '')).lower()
        source_url = str(metadata.get('source_url', '')).lower()

        is_usgs_source = any([
            'usgs' in source_text,
            'usgs' in provider_text,
            'usgs.gov' in source_url,
            'geological survey' in source_text,
            'geological survey' in provider_text
        ])

        if not is_usgs_source:
            return {}

        return {
            'licensing': DetectionResult(
                value='public_domain',
                confidence=0.95,
                reasoning='USGS data source detected - US Government data is public domain',
                patterns_matched=['usgs_source']
            ),
            'pricing': DetectionResult(
                value='free',
                confidence=0.95,
                reasoning='USGS data is freely available to the public',
                patterns_matched=['usgs_policy']
            ),
            'access_requirements': DetectionResult(
                value='none',
                confidence=0.9,
                reasoning='USGS data typically requires no registration',
                patterns_matched=['usgs_open_access']
            )
        }


class NASADetector:
    """
    Specialized detector for NASA datasets.

    NASA data typically follows consistent patterns:
    - Legal: Public Domain (US Government)
    - Pricing: Free
    - Access: No registration required for most data
    """

    @staticmethod
    def detect_nasa_licensing(metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """Detect licensing for NASA datasets."""
        logger.debug("Applying NASA-specific detection rules")

        # Check if this is definitely a NASA dataset
        source_text = str(metadata.get('data_source', '')).lower()
        provider_text = str(metadata.get('provider', '')).lower()
        source_url = str(metadata.get('source_url', '')).lower()

        is_nasa_source = any([
            'nasa' in source_text,
            'nasa' in provider_text,
            'nasa.gov' in source_url,
            'earthdata.nasa.gov' in source_url,
            'cmr.earthdata.nasa.gov' in source_url
        ])

        if not is_nasa_source:
            return {}

        # Check for restricted access products
        title = str(metadata.get('title', '')).lower()
        description = str(metadata.get('description', '')).lower()

        access_requirements = 'none'  # Default for NASA

        # Some NASA datasets require Earthdata login
        earthdata_indicators = [
            'earthdata', 'eosdis', 'daac', 'distributed active archive'
        ]

        if any(indicator in source_url or indicator in description for indicator in earthdata_indicators):
            access_requirements = 'registration'

        return {
            'licensing': DetectionResult(
                value='public_domain',
                confidence=0.95,
                reasoning='NASA data source detected - US Government data is public domain',
                patterns_matched=['nasa_source']
            ),
            'pricing': DetectionResult(
                value='free',
                confidence=0.95,
                reasoning='NASA data is freely available to the public',
                patterns_matched=['nasa_policy']
            ),
            'access_requirements': DetectionResult(
                value=access_requirements,
                confidence=0.85,
                reasoning=f'NASA access: {access_requirements} based on distribution system',
                patterns_matched=['nasa_access_analysis']
            )
        }


class ESADetector:
    """
    Specialized detector for ESA (European Space Agency) datasets.

    ESA data patterns:
    - Legal: Varies (often proprietary but with open access)
    - Pricing: Free for scientific use, may be paid for commercial
    - Access: Registration often required
    """

    @staticmethod
    def detect_esa_licensing(metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """Detect licensing for ESA datasets."""
        logger.debug("Applying ESA-specific detection rules")

        # Check if this is definitely an ESA dataset
        source_text = str(metadata.get('data_source', '')).lower()
        provider_text = str(metadata.get('provider', '')).lower()
        source_url = str(metadata.get('source_url', '')).lower()

        is_esa_source = any([
            'esa' in source_text,
            'esa' in provider_text,
            'esa.int' in source_url,
            'european space agency' in source_text,
            'european space agency' in provider_text,
            'copernicus' in source_text,
            'sentinel' in str(metadata.get('title', '')).lower()
        ])

        if not is_esa_source:
            return {}

        title = str(metadata.get('title', '')).lower()
        description = str(metadata.get('description', '')).lower()

        # ESA/Copernicus data is typically free but requires registration
        licensing = 'open_government'  # Copernicus data is open
        pricing = 'free'
        access_requirements = 'registration'

        # Check for Copernicus/Sentinel data (fully open)
        copernicus_indicators = [
            'copernicus', 'sentinel', 'c3s', 'cams'
        ]

        if any(indicator in title or indicator in description for indicator in copernicus_indicators):
            licensing = 'open_government'
            pricing = 'free'
            access_requirements = 'registration'  # Copernicus Hub requires registration

        return {
            'licensing': DetectionResult(
                value=licensing,
                confidence=0.8,
                reasoning='ESA data source detected - typically open government data',
                patterns_matched=['esa_source']
            ),
            'pricing': DetectionResult(
                value=pricing,
                confidence=0.8,
                reasoning='ESA data typically free for scientific use',
                patterns_matched=['esa_policy']
            ),
            'access_requirements': DetectionResult(
                value=access_requirements,
                confidence=0.9,
                reasoning='ESA data typically requires registration',
                patterns_matched=['esa_access_policy']
            )
        }


class SourceSpecificLicensingClassifier(LicensingClassifier):
    """
    Enhanced licensing classifier that applies source-specific rules.

    Extends the base LicensingClassifier with knowledge of major data provider
    policies and patterns. Follows Open-Closed Principle - can be extended
    with new source detectors without modifying existing code.
    """

    def __init__(self):
        """Initialize with base detectors and source-specific rules."""
        super().__init__()

        # Register source-specific detectors
        self.source_detectors = [
            OrdnanceSurveyDetector.detect_os_licensing,
            USGSDetector.detect_usgs_licensing,
            NASADetector.detect_nasa_licensing,
            ESADetector.detect_esa_licensing
        ]

    def classify_dataset(self, metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """
        Classify dataset using source-specific rules first, then fallback to base detection.

        Args:
            metadata: Raw dataset metadata dictionary

        Returns:
            Dictionary with detection results for each dimension
        """
        logger.info(f"Classifying dataset with source-specific rules: {metadata.get('title', 'Unknown')}")

        # Try source-specific detection first
        for detector in self.source_detectors:
            try:
                source_results = detector(metadata)
                if source_results:
                    # Source-specific detection found - use these results
                    logger.info(f"Applied source-specific detection: {detector.__name__}")

                    # Ensure we have all three dimensions
                    default_results = super().classify_dataset(metadata)

                    # Merge source-specific results with defaults
                    final_results = {}
                    for dimension in ['licensing', 'pricing', 'access_requirements']:
                        if dimension in source_results:
                            final_results[dimension] = source_results[dimension]
                        else:
                            final_results[dimension] = default_results[dimension]

                    return final_results
            except Exception as e:
                logger.warning(f"Error in source-specific detector {detector.__name__}: {e}")
                continue

        # No source-specific rules applied - use base detection
        logger.debug("No source-specific rules matched - using base detection")
        return super().classify_dataset(metadata)


# Convenience function for easy integration
def classify_dataset_with_source_rules(metadata: Dict[str, Any]) -> Dict[str, str]:
    """
    Convenience function to classify dataset licensing with source-specific rules.

    Args:
        metadata: Raw dataset metadata dictionary

    Returns:
        Dictionary with licensing classifications: {'licensing': str, 'pricing': str, 'access_requirements': str}
    """
    classifier = SourceSpecificLicensingClassifier()
    full_results = classifier.classify_dataset(metadata)
    return {
        dimension: result.value
        for dimension, result in full_results.items()
    }