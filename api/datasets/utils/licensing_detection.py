"""
Automated licensing detection system for three-dimensional licensing classification.

This module provides automated detection of licensing, pricing, and access requirements
from raw dataset metadata following KISS and SOLID principles.

The system separates three distinct concerns:
1. Legal Licensing - What is the legal framework/licence?
2. Pricing - What does it cost to access the data?
3. Access Requirements - What authentication/registration is needed?

Each detector class has a single responsibility and can be used independently.
"""

import re
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DetectionResult:
    """Result of licensing detection with confidence score and reasoning."""
    value: str
    confidence: float  # 0.0 to 1.0
    reasoning: str
    patterns_matched: List[str]


class BaseDetector(ABC):
    """Abstract base class for licensing dimension detectors following SOLID principles."""

    @abstractmethod
    def detect(self, metadata: Dict[str, Any]) -> DetectionResult:
        """
        Detect licensing dimension from metadata.

        Args:
            metadata: Raw dataset metadata dictionary

        Returns:
            DetectionResult with classification and confidence
        """
        pass

    def _extract_text_fields(self, metadata: Dict[str, Any], field_names: List[str]) -> str:
        """
        Extract and concatenate text from specified metadata fields.

        Args:
            metadata: Raw metadata dictionary
            field_names: List of field names to extract

        Returns:
            Concatenated text in lowercase for pattern matching
        """
        text_parts = []
        for field_name in field_names:
            value = metadata.get(field_name, '')
            if isinstance(value, str) and value.strip():
                text_parts.append(value.strip().lower())
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, str) and item.strip():
                        text_parts.append(item.strip().lower())

        return ' '.join(text_parts)

    def _match_patterns(self, text: str, patterns: Dict[str, List[str]]) -> Tuple[Optional[str], List[str]]:
        """
        Match text against pattern dictionary.

        Args:
            text: Text to search in
            patterns: Dict mapping classification to list of patterns

        Returns:
            Tuple of (matched_classification, matched_patterns)
        """
        for classification, pattern_list in patterns.items():
            matched_patterns = []
            for pattern in pattern_list:
                if re.search(pattern, text, re.IGNORECASE):
                    matched_patterns.append(pattern)

            if matched_patterns:
                return classification, matched_patterns

        return None, []


class LegalLicensingDetector(BaseDetector):
    """
    Detector for legal licensing framework following Single Responsibility Principle.

    Focuses solely on identifying the legal licence/framework under which data is provided.
    Does not consider cost or access requirements - those are separate concerns.
    """

    # Legal licensing patterns - focused on legal frameworks only
    LEGAL_PATTERNS = {
        'public_domain': [
            r'\bpublic\s+domain\b',
            r'\bno\s+rights?\s+reserved\b',
            r'\bunrestricted\s+use\b',
            r'\bcc0\b',
            r'\bcreative\s+commons\s+zero\b'
        ],
        'cc_by': [
            r'\bcc\s+by\b',
            r'\bcreative\s+commons\s+attribution\b',
            r'\bcc\s+attribution\b',
            r'\bcc-by\b'
        ],
        'cc_by_sa': [
            r'\bcc\s+by-sa\b',
            r'\bcc\s+by\s+sa\b',
            r'\bcreative\s+commons\s+attribution\s+share\s?alike\b',
            r'\bcc-by-sa\b'
        ],
        'open_government': [
            r'\bopen\s+government\s+licen[cs]e\b',
            r'\bogl\b',
            r'\buk\s+open\s+government\b',
            r'\bgovernment\s+licen[cs]e\b',
            r'\bopen\s+data\s+commons\b'
        ],
        'proprietary': [
            r'\bproprietary\b',
            r'\ball\s+rights?\s+reserved\b',
            r'\bcopyright\b.*\breserved\b',
            r'\bcommercial\s+licen[cs]e\b',
            r'\bpaid\s+licen[cs]e\b'
        ]
    }

    # Fields to examine for legal licensing information
    LEGAL_FIELDS = [
        'licence', 'license', 'legal_constraints', 'rights', 'copyright',
        'intellectual_property_rights', 'use_constraints', 'licensing'
    ]

    def detect(self, metadata: Dict[str, Any]) -> DetectionResult:
        """Detect legal licensing framework from metadata."""
        logger.debug("Detecting legal licensing framework")

        # Extract relevant text fields
        text = self._extract_text_fields(metadata, self.LEGAL_FIELDS)

        if not text:
            return DetectionResult(
                value='unknown',
                confidence=0.1,
                reasoning='No legal licensing information found in metadata',
                patterns_matched=[]
            )

        # Try to match against legal patterns
        classification, matched_patterns = self._match_patterns(text, self.LEGAL_PATTERNS)

        if classification:
            confidence = self._calculate_confidence(classification, matched_patterns, text)
            reasoning = f"Detected '{classification}' based on patterns: {matched_patterns}"
            logger.debug(f"Legal licensing detected: {classification} (confidence: {confidence})")

            return DetectionResult(
                value=classification,
                confidence=confidence,
                reasoning=reasoning,
                patterns_matched=matched_patterns
            )

        # Check for legacy open/restricted patterns as fallback
        if any(term in text for term in ['open', 'free', 'unrestricted']):
            return DetectionResult(
                value='open_government',  # Conservative default for open data
                confidence=0.3,
                reasoning='Generic open data indicators found, defaulting to open government licence',
                patterns_matched=['open/free indicators']
            )

        return DetectionResult(
            value='unknown',
            confidence=0.1,
            reasoning='Legal licensing framework could not be determined from available metadata',
            patterns_matched=[]
        )

    def _calculate_confidence(self, classification: str, matched_patterns: List[str], text: str) -> float:
        """Calculate confidence score based on pattern matches."""
        base_confidence = 0.7  # Base confidence for any pattern match

        # Increase confidence for multiple pattern matches
        pattern_bonus = min(0.2, len(matched_patterns) * 0.1)

        # Increase confidence for specific strong indicators
        strong_indicators = {
            'public_domain': ['public domain', 'cc0'],
            'cc_by': ['creative commons attribution', 'cc by'],
            'cc_by_sa': ['cc by-sa', 'share alike'],
            'open_government': ['open government licence', 'ogl'],
            'proprietary': ['all rights reserved', 'proprietary']
        }

        strong_bonus = 0.0
        if classification in strong_indicators:
            for indicator in strong_indicators[classification]:
                if indicator in text:
                    strong_bonus = 0.2
                    break

        return min(1.0, base_confidence + pattern_bonus + strong_bonus)


class PricingDetector(BaseDetector):
    """
    Detector for pricing model following Single Responsibility Principle.

    Focuses solely on identifying the cost model for accessing the dataset.
    Does not consider legal licensing or access requirements - those are separate concerns.
    """

    # Pricing model patterns - focused on cost/payment only
    PRICING_PATTERNS = {
        'free': [
            r'\bfree\b',
            r'\bno\s+cost\b',
            r'\bno\s+charge\b',
            r'\bfree\s+of\s+charge\b',
            r'\bcomplimentary\b',
            r'\b£0\b',
            r'\b\$0\b',
            r'\b€0\b',
            r'\bzero\s+cost\b'
        ],
        'paid': [
            r'\bpaid\b',
            r'\bpayment\s+required\b',
            r'\bcost\b',
            r'\bprice\b',
            r'\bfee\b',
            r'\bcharge\b',
            r'\b£\d+\b',
            r'\b\$\d+\b',
            r'\b€\d+\b',
            r'\bcommercial\s+use\b.*\bfee\b'
        ],
        'freemium': [
            r'\bfreemium\b',
            r'\bbasic\s+free\b',
            r'\bfree\s+tier\b',
            r'\bpremium\s+features\b',
            r'\bfree\s+with\s+limitations\b'
        ],
        'subscription': [
            r'\bsubscription\b',
            r'\bmonthly\s+fee\b',
            r'\bannual\s+fee\b',
            r'\bmembership\b',
            r'\brecurring\s+payment\b'
        ]
    }

    # Fields to examine for pricing information
    PRICING_FIELDS = [
        'price', 'cost', 'fee', 'payment', 'billing', 'subscription',
        'commercial_constraints', 'access_constraints', 'financial_constraints',
        'use_limitations', 'pricing_model', 'licence', 'license'
    ]

    def detect(self, metadata: Dict[str, Any]) -> DetectionResult:
        """Detect pricing model from metadata."""
        logger.debug("Detecting pricing model")

        # Extract relevant text fields
        text = self._extract_text_fields(metadata, self.PRICING_FIELDS)

        if not text:
            return DetectionResult(
                value='unknown',
                confidence=0.1,
                reasoning='No pricing information found in metadata',
                patterns_matched=[]
            )

        # Try to match against pricing patterns
        classification, matched_patterns = self._match_patterns(text, self.PRICING_PATTERNS)

        if classification:
            confidence = self._calculate_confidence(classification, matched_patterns, text)
            reasoning = f"Detected '{classification}' based on patterns: {matched_patterns}"
            logger.debug(f"Pricing model detected: {classification} (confidence: {confidence})")

            return DetectionResult(
                value=classification,
                confidence=confidence,
                reasoning=reasoning,
                patterns_matched=matched_patterns
            )

        # Heuristic: Government and academic sources often free
        source_indicators = self._extract_text_fields(metadata, ['data_source', 'source', 'provider', 'organisation'])
        if any(term in source_indicators for term in ['government', 'gov', 'academic', 'university', 'usgs', 'nasa']):
            return DetectionResult(
                value='free',
                confidence=0.4,
                reasoning='Government/academic source suggests free access',
                patterns_matched=['government/academic indicator']
            )

        return DetectionResult(
            value='unknown',
            confidence=0.1,
            reasoning='Pricing model could not be determined from available metadata',
            patterns_matched=[]
        )

    def _calculate_confidence(self, classification: str, matched_patterns: List[str], text: str) -> float:
        """Calculate confidence score based on pattern matches."""
        base_confidence = 0.7  # Base confidence for any pattern match

        # Increase confidence for multiple pattern matches
        pattern_bonus = min(0.2, len(matched_patterns) * 0.1)

        # Increase confidence for explicit pricing indicators
        explicit_indicators = {
            'free': ['free of charge', 'no cost', 'complimentary'],
            'paid': ['payment required', 'fee applies', 'cost'],
            'subscription': ['monthly fee', 'annual subscription'],
            'freemium': ['free tier', 'premium features']
        }

        explicit_bonus = 0.0
        if classification in explicit_indicators:
            for indicator in explicit_indicators[classification]:
                if indicator in text:
                    explicit_bonus = 0.2
                    break

        return min(1.0, base_confidence + pattern_bonus + explicit_bonus)


class AccessRequirementsDetector(BaseDetector):
    """
    Detector for access requirements following Single Responsibility Principle.

    Focuses solely on identifying authentication/registration requirements.
    Does not consider legal licensing or pricing - those are separate concerns.
    """

    # Access requirements patterns - focused on authentication/registration only
    ACCESS_PATTERNS = {
        'none': [
            r'\bno\s+registration\b',
            r'\bno\s+authentication\b',
            r'\bno\s+login\b',
            r'\banonymous\s+access\b',
            r'\bpublic\s+access\b',
            r'\bdirect\s+download\b',
            r'\bno\s+account\s+required\b'
        ],
        'registration': [
            r'\bregistration\s+required\b',
            r'\bsign\s+up\b',
            r'\bcreate\s+account\b',
            r'\buser\s+registration\b',
            r'\bregister\s+to\s+access\b',
            r'\baccount\s+needed\b'
        ],
        'authentication': [
            r'\blogin\s+required\b',
            r'\bauthentication\b',
            r'\bpassword\s+protected\b',
            r'\buser\s+credentials\b',
            r'\bsign\s+in\b'
        ],
        'approval': [
            r'\bapproval\s+required\b',
            r'\bmanual\s+approval\b',
            r'\bapplication\s+process\b',
            r'\brequest\s+access\b',
            r'\bpermission\s+needed\b',
            r'\bauthorisation\s+required\b',
            r'\baccess\s+control\b'
        ]
    }

    # Fields to examine for access requirements
    ACCESS_FIELDS = [
        'access_constraints', 'access_requirements', 'authentication',
        'registration', 'login', 'user_requirements', 'access_method',
        'security_constraints', 'access_control', 'user_access'
    ]

    def detect(self, metadata: Dict[str, Any]) -> DetectionResult:
        """Detect access requirements from metadata."""
        logger.debug("Detecting access requirements")

        # Extract relevant text fields
        text = self._extract_text_fields(metadata, self.ACCESS_FIELDS)

        if not text:
            # Check for URL patterns that might indicate access requirements
            url_text = self._extract_text_fields(metadata, ['source_url', 'access_url', 'download_url'])
            if 'login' in url_text or 'register' in url_text or 'auth' in url_text:
                return DetectionResult(
                    value='authentication',
                    confidence=0.3,
                    reasoning='Authentication indicators found in URLs',
                    patterns_matched=['url-based indicators']
                )

            return DetectionResult(
                value='unknown',
                confidence=0.1,
                reasoning='No access requirement information found in metadata',
                patterns_matched=[]
            )

        # Try to match against access requirement patterns
        classification, matched_patterns = self._match_patterns(text, self.ACCESS_PATTERNS)

        if classification:
            confidence = self._calculate_confidence(classification, matched_patterns, text)
            reasoning = f"Detected '{classification}' based on patterns: {matched_patterns}"
            logger.debug(f"Access requirements detected: {classification} (confidence: {confidence})")

            return DetectionResult(
                value=classification,
                confidence=confidence,
                reasoning=reasoning,
                patterns_matched=matched_patterns
            )

        # Heuristic: Government sources often have registration requirements
        source_indicators = self._extract_text_fields(metadata, ['data_source', 'source', 'provider'])
        if any(term in source_indicators for term in ['ordnance survey', 'os ', 'government']):
            return DetectionResult(
                value='registration',
                confidence=0.3,
                reasoning='Government source suggests registration may be required',
                patterns_matched=['government source indicator']
            )

        return DetectionResult(
            value='unknown',
            confidence=0.1,
            reasoning='Access requirements could not be determined from available metadata',
            patterns_matched=[]
        )

    def _calculate_confidence(self, classification: str, matched_patterns: List[str], text: str) -> float:
        """Calculate confidence score based on pattern matches."""
        base_confidence = 0.7  # Base confidence for any pattern match

        # Increase confidence for multiple pattern matches
        pattern_bonus = min(0.2, len(matched_patterns) * 0.1)

        # Increase confidence for explicit access requirement indicators
        explicit_indicators = {
            'none': ['no registration', 'public access', 'anonymous access'],
            'registration': ['registration required', 'sign up', 'create account'],
            'authentication': ['login required', 'authentication', 'sign in'],
            'approval': ['approval required', 'application process', 'request access']
        }

        explicit_bonus = 0.0
        if classification in explicit_indicators:
            for indicator in explicit_indicators[classification]:
                if indicator in text:
                    explicit_bonus = 0.2
                    break

        return min(1.0, base_confidence + pattern_bonus + explicit_bonus)


class LicensingClassifier:
    """
    Coordinator class for three-dimensional licensing classification.

    Follows the Single Responsibility Principle by coordinating the three
    specialized detectors without implementing detection logic itself.

    Uses Dependency Inversion - depends on detector abstractions rather than concrete classes.
    """

    def __init__(self,
                 legal_detector: BaseDetector = None,
                 pricing_detector: BaseDetector = None,
                 access_detector: BaseDetector = None):
        """
        Initialize with detector instances.

        Args:
            legal_detector: Detector for legal licensing (defaults to LegalLicensingDetector)
            pricing_detector: Detector for pricing model (defaults to PricingDetector)
            access_detector: Detector for access requirements (defaults to AccessRequirementsDetector)
        """
        self.legal_detector = legal_detector or LegalLicensingDetector()
        self.pricing_detector = pricing_detector or PricingDetector()
        self.access_detector = access_detector or AccessRequirementsDetector()

    def classify_dataset(self, metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """
        Classify dataset across all three licensing dimensions.

        Args:
            metadata: Raw dataset metadata dictionary

        Returns:
            Dictionary with detection results for each dimension
        """
        logger.info(f"Classifying dataset: {metadata.get('title', 'Unknown')}")

        try:
            results = {
                'licensing': self.legal_detector.detect(metadata),
                'pricing': self.pricing_detector.detect(metadata),
                'access_requirements': self.access_detector.detect(metadata)
            }

            # Log classification summary
            summary = {
                dimension: f"{result.value} ({result.confidence:.2f})"
                for dimension, result in results.items()
            }
            logger.info(f"Classification complete: {summary}")

            return results

        except Exception as e:
            logger.error(f"Error during licensing classification: {e}")
            # Return safe defaults on error
            return {
                'licensing': DetectionResult('unknown', 0.0, f'Error during detection: {e}', []),
                'pricing': DetectionResult('unknown', 0.0, f'Error during detection: {e}', []),
                'access_requirements': DetectionResult('unknown', 0.0, f'Error during detection: {e}', [])
            }

    def get_simplified_results(self, metadata: Dict[str, Any]) -> Dict[str, str]:
        """
        Get simplified classification results (just the values).

        Args:
            metadata: Raw dataset metadata dictionary

        Returns:
            Dictionary with just the classification values
        """
        full_results = self.classify_dataset(metadata)
        return {
            dimension: result.value
            for dimension, result in full_results.items()
        }


# Convenience function for easy integration
def classify_dataset_licensing(metadata: Dict[str, Any]) -> Dict[str, str]:
    """
    Convenience function to classify dataset licensing across all three dimensions.

    Args:
        metadata: Raw dataset metadata dictionary

    Returns:
        Dictionary with licensing classifications: {'licensing': str, 'pricing': str, 'access_requirements': str}
    """
    classifier = LicensingClassifier()
    return classifier.get_simplified_results(metadata)