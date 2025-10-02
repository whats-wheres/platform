# Automated Licensing Detection System

## Overview

The automated licensing detection system classifies datasets into a three-dimensional licensing framework:

1. **Legal Licensing** - The legal framework/licence under which data is provided
2. **Pricing** - The cost model for accessing the dataset
3. **Access Requirements** - Authentication/registration requirements

This system follows KISS (Keep It Simple, Stupid) and SOLID principles to ensure maintainability and extensibility.

## Architecture

### Core Components

- **Base Detectors** (`datasets/utils/licensing_detection.py`)
  - `LegalLicensingDetector` - Detects legal licensing frameworks
  - `PricingDetector` - Detects pricing models
  - `AccessRequirementsDetector` - Detects access requirements
  - `LicensingClassifier` - Coordinates all three detectors

- **Source-Specific Detection** (`datasets/utils/source_specific_detection.py`)
  - Contains specialized rules for known data providers
  - Extends base detection with provider-specific knowledge
  - `SourceSpecificLicensingClassifier` - Enhanced classifier with source rules

- **Integration** (`datasets/harvesters/base_harvester.py`)
  - Integrated into `BaseHarvester` for automatic classification during harvesting
  - New datasets automatically get three-dimensional classification

### Data Model Fields

The system populates three fields in the `Dataset` model:
- `licensing` - Legal licensing (e.g., 'public_domain', 'cc_by', 'open_government', 'proprietary')
- `pricing` - Pricing model (e.g., 'free', 'paid', 'freemium', 'subscription')
- `access_requirements` - Access requirements (e.g., 'none', 'registration', 'authentication', 'approval')

## Supported Data Sources

### Current Source-Specific Rules

#### Ordnance Survey (UK)
- **Legal Licensing**: `open_government` (Open Government Licence)
- **Pricing**: `free` for open data, `paid` for premium products (MasterMap, AddressBase)
- **Access Requirements**: `registration` for most products, `approval` for premium
- **Detection Pattern**: 'ordnance survey', 'os.uk', 'ordnancesurvey.co.uk'

#### USGS (United States Geological Survey)
- **Legal Licensing**: `public_domain` (US Government data)
- **Pricing**: `free` (all USGS data is freely available)
- **Access Requirements**: `none` (no registration required)
- **Detection Pattern**: 'usgs', 'usgs.gov', 'geological survey'

#### NASA
- **Legal Licensing**: `public_domain` (US Government data)
- **Pricing**: `free` (all NASA data is freely available)
- **Access Requirements**: `none` for most data, `registration` for Earthdata
- **Detection Pattern**: 'nasa', 'nasa.gov', 'earthdata.nasa.gov'

#### ESA (European Space Agency)
- **Legal Licensing**: `open_government` (Copernicus/open data policy)
- **Pricing**: `free` for scientific use
- **Access Requirements**: `registration` (most ESA data requires registration)
- **Detection Pattern**: 'esa', 'esa.int', 'copernicus', 'sentinel'

## Adding New Data Sources

### Step 1: Identify Source Characteristics

Before adding a new data source, research their licensing policies:

1. **Legal Framework**: What licence do they use?
   - Government data: usually `open_government` or `public_domain`
   - Academic: often `cc_by` or `proprietary`
   - Commercial: typically `proprietary`

2. **Pricing Model**: How do they charge for data?
   - `free`: No cost
   - `paid`: One-time payment
   - `freemium`: Free tier with paid upgrades
   - `subscription`: Ongoing payments

3. **Access Requirements**: What's needed to access data?
   - `none`: Direct download
   - `registration`: Account creation required
   - `authentication`: Login required
   - `approval`: Manual approval process

### Step 2: Create Source Detector

Add a new detector class to `datasets/utils/source_specific_detection.py`:

```python
class NewSourceDetector:
    """
    Specialized detector for [New Source Name] datasets.

    [New Source] data typically follows these patterns:
    - Legal: [typical legal framework]
    - Pricing: [typical pricing model]
    - Access: [typical access requirements]
    """

    @staticmethod
    def detect_newsource_licensing(metadata: Dict[str, Any]) -> Dict[str, DetectionResult]:
        """Detect licensing for [New Source] datasets."""
        logger.debug("Applying [New Source]-specific detection rules")

        # Check if this is definitely a [New Source] dataset
        source_text = str(metadata.get('data_source', '')).lower()
        provider_text = str(metadata.get('provider', '')).lower()
        source_url = str(metadata.get('source_url', '')).lower()

        is_newsource = any([
            'new source name' in source_text,
            'new source' in provider_text,
            'newsource.com' in source_url,
            # Add other identifying patterns
        ])

        if not is_newsource:
            return {}

        # Analyse dataset characteristics
        title = str(metadata.get('title', '')).lower()
        description = str(metadata.get('description', '')).lower()

        # Set default values based on source policy
        licensing = 'default_legal_framework'
        pricing = 'default_pricing_model'
        access_requirements = 'default_access_requirements'

        # Add specific product detection logic
        if 'premium product indicator' in title or 'premium' in description:
            pricing = 'paid'
            access_requirements = 'approval'

        # Return detection results
        return {
            'licensing': DetectionResult(
                value=licensing,
                confidence=0.9,
                reasoning='[New Source] data source detected - using [source] policy rules',
                patterns_matched=['newsource_pattern']
            ),
            'pricing': DetectionResult(
                value=pricing,
                confidence=0.8,
                reasoning=f'[New Source] pricing model: {pricing} based on product analysis',
                patterns_matched=['newsource_product_analysis']
            ),
            'access_requirements': DetectionResult(
                value=access_requirements,
                confidence=0.8,
                reasoning=f'[New Source] access: {access_requirements} based on product type',
                patterns_matched=['newsource_access_policy']
            )
        }
```

### Step 3: Register the Detector

Add the new detector to the `SourceSpecificLicensingClassifier`:

```python
# In SourceSpecificLicensingClassifier.__init__()
self.source_detectors = [
    OrdnanceSurveyDetector.detect_os_licensing,
    USGSDetector.detect_usgs_licensing,
    NASADetector.detect_nasa_licensing,
    ESADetector.detect_esa_licensing,
    NewSourceDetector.detect_newsource_licensing,  # Add new detector
]
```

### Step 4: Create Tests

Add comprehensive tests to `datasets/tests/test_licensing_detection.py`:

```python
class TestNewSourceDetector(unittest.TestCase):
    """Test [New Source] source-specific detection."""

    def test_newsource_dataset_detection(self):
        """Test detection of [New Source] datasets."""
        metadata = {
            'data_source': '[New Source Name]',
            'provider': '[New Source Official Name]',
            'source_url': 'https://newsource.com/data'
        }
        results = NewSourceDetector.detect_newsource_licensing(metadata)

        self.assertEqual(results['licensing'].value, 'expected_legal_framework')
        self.assertEqual(results['pricing'].value, 'expected_pricing_model')
        self.assertEqual(results['access_requirements'].value, 'expected_access_requirements')
        self.assertGreater(results['licensing'].confidence, 0.8)

    def test_newsource_premium_detection(self):
        """Test detection of premium [New Source] products."""
        metadata = {
            'data_source': '[New Source]',
            'title': '[Premium Product Name]',
            'description': 'Premium product with advanced features'
        }
        results = NewSourceDetector.detect_newsource_licensing(metadata)

        # Assert expected premium characteristics
        self.assertEqual(results['pricing'].value, 'paid')

    def test_non_newsource_dataset(self):
        """Test that non-[New Source] datasets are not processed."""
        metadata = {
            'data_source': 'Other Provider',
            'title': 'Other Dataset'
        }
        results = NewSourceDetector.detect_newsource_licensing(metadata)

        self.assertEqual(results, {})
```

### Step 5: Update Documentation

1. Add the new source to the "Supported Data Sources" section above
2. Include detection patterns and typical classification values
3. Document any special cases or exceptions

## Pattern Matching Guidelines

### Legal Licensing Patterns

- **Public Domain**: 'public domain', 'no rights reserved', 'unrestricted use', 'cc0'
- **Creative Commons BY**: 'cc by', 'creative commons attribution', 'cc-by'
- **Creative Commons BY-SA**: 'cc by-sa', 'share alike', 'cc-by-sa'
- **Open Government**: 'open government licence', 'ogl', 'government licence'
- **Proprietary**: 'proprietary', 'all rights reserved', 'commercial license'

### Pricing Patterns

- **Free**: 'free', 'no cost', 'no charge', 'complimentary', '£0', '$0', '€0'
- **Paid**: 'paid', 'payment required', 'cost', 'price', 'fee', '£\d+', '$\d+', '€\d+'
- **Freemium**: 'freemium', 'basic free', 'free tier', 'premium features'
- **Subscription**: 'subscription', 'monthly fee', 'annual fee', 'membership'

### Access Requirements Patterns

- **None**: 'no registration', 'no authentication', 'anonymous access', 'direct download'
- **Registration**: 'registration required', 'sign up', 'create account', 'user registration'
- **Authentication**: 'login required', 'authentication', 'password protected', 'sign in'
- **Approval**: 'approval required', 'manual approval', 'application process', 'request access'

## Testing

Run the complete test suite:

```bash
python manage.py test datasets.tests.test_licensing_detection
```

Individual test classes:
```bash
python manage.py test datasets.tests.test_licensing_detection.TestLegalLicensingDetector
python manage.py test datasets.tests.test_licensing_detection.TestNewSourceDetector
```

## Integration with Harvesters

The detection system is automatically integrated into all harvesters via `BaseHarvester`. New datasets will automatically receive three-dimensional classification during harvesting.

### Manual Classification

For one-off classification:

```python
from datasets.utils.source_specific_detection import classify_dataset_with_source_rules

metadata = {
    'data_source': 'Example Provider',
    'title': 'Example Dataset',
    'licence': 'Creative Commons BY',
    'cost': 'Free',
    'access_method': 'Registration required'
}

results = classify_dataset_with_source_rules(metadata)
# Returns: {'licensing': 'cc_by', 'pricing': 'free', 'access_requirements': 'registration'}
```

## Maintenance

### Monitoring Detection Accuracy

1. Check harvester logs for 'unknown' classifications
2. Review confidence scores - low confidence may indicate need for new patterns
3. Monitor user feedback about incorrect classifications

### Updating Patterns

1. Add new patterns to the appropriate detector class
2. Update confidence calculation if needed
3. Add tests for new patterns
4. Update documentation

### Source Policy Changes

When a data provider changes their licensing policy:

1. Update the appropriate source detector
2. Run migration to reclassify existing datasets
3. Update documentation with new policy information

## Error Handling

The system is designed to fail gracefully:
- Unknown patterns default to 'unknown' with low confidence
- Errors in source detectors fall back to base detection
- Malformed metadata returns safe defaults
- All errors are logged for monitoring

## Performance Considerations

- Pattern matching is optimized for speed
- Source-specific detection runs first (most accurate)
- Fallback to base detection if no source rules match
- Caching of compiled regex patterns
- Minimal memory footprint

## Security Considerations

- Input sanitization prevents regex injection
- No external API calls during detection
- Read-only operation - no data modification
- Logging does not expose sensitive metadata