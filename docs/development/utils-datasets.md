# Licensing Detection Utils

Quick reference for the automated licensing detection system.

## Quick Start

```python
from datasets.utils.source_specific_detection import classify_dataset_with_source_rules

# Classify a dataset
metadata = {
    'data_source': 'USGS',
    'title': 'Digital Elevation Model',
    'licence': 'Public domain',
    'source_url': 'https://usgs.gov/data'
}

results = classify_dataset_with_source_rules(metadata)
# Returns: {'licensing': 'public_domain', 'pricing': 'free', 'access_requirements': 'none'}
```

## Supported Sources

| Source | Legal Licensing | Pricing | Access Requirements |
|--------|----------------|---------|-------------------|
| **Ordnance Survey** | `open_government` | `free`/`paid` | `registration`/`approval` |
| **USGS** | `public_domain` | `free` | `none` |
| **NASA** | `public_domain` | `free` | `none`/`registration` |
| **ESA** | `open_government` | `free` | `registration` |

## Adding New Sources

1. Create detector class in `source_specific_detection.py`
2. Register in `SourceSpecificLicensingClassifier`
3. Add tests in `test_licensing_detection.py`
4. Update documentation in `docs/licensing-detection.md`

See full documentation: [docs/licensing-detection.md](../../../docs/licensing-detection.md)

## Classification Values

### Legal Licensing
- `public_domain` - No restrictions
- `cc_by` - Creative Commons Attribution
- `cc_by_sa` - Creative Commons Attribution Share-Alike
- `open_government` - Open Government Licence
- `proprietary` - Proprietary/commercial licence
- `unknown` - Could not determine

### Pricing
- `free` - No cost
- `paid` - One-time payment
- `freemium` - Free tier with paid features
- `subscription` - Recurring payment
- `unknown` - Could not determine

### Access Requirements
- `none` - No registration/authentication
- `registration` - Account creation required
- `authentication` - Login required
- `approval` - Manual approval needed
- `unknown` - Could not determine

## Integration

The system is automatically integrated into `BaseHarvester`. All new datasets receive automatic three-dimensional classification during harvesting.

## Testing

```bash
python manage.py test datasets.tests.test_licensing_detection
```