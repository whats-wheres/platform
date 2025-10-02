# Comprehensive Nominatim Performance Test Suite

This test suite provides comprehensive evaluation of Nominatim geocoding service performance and accuracy across multiple dimensions: speed, accuracy, language support, and global coverage.

## Overview

The test suite consists of **200+ carefully curated test queries** covering:

- **50 major world cities** (multi-language/script)
- **30 street addresses** (various international formats)
- **25 postcodes/ZIP codes** (6+ country formats)
- **40 natural language queries** (complex context)
- **25 fuzzy/misspelled queries**
- **30 ambiguous location names** (multiple matches)

## Test Categories

### 🌍 Geographic Coverage
- **Latin Script**: English, French, German, Spanish, Portuguese
- **Cyrillic**: Russian, Ukrainian, Bulgarian, Serbian
- **Arabic**: Arabic script locations
- **East Asian**: Chinese, Japanese, Korean
- **Other Scripts**: Hindi (Devanagari), Thai, Greek

### 📍 Query Types
- **Simple Places**: City names, countries, regions
- **Street Addresses**: Full addresses with house numbers
- **Postcodes**: ZIP codes and postal codes (international formats)
- **Natural Language**: "restaurants near times square", "hotels in tokyo"
- **Fuzzy Matching**: Misspelled and partial queries
- **Ambiguous Names**: Places with same name in multiple countries

### ⚡ Performance Metrics
- **Response Time**: Average, median, 95th percentile
- **Accuracy Score**: Expected vs actual location matching
- **Confidence Score**: Nominatim's importance field
- **Completeness Score**: Address component completeness
- **Language Support**: Unicode/script handling capability
- **Geographic Precision**: Coordinate-level accuracy

## Usage

### Quick Start

```bash
# Run quick performance test (essential queries)
python manage.py test_nominatim_performance --quick

# Run all comprehensive tests
python manage.py test_nominatim_performance --all

# Test specific suite
python manage.py test_nominatim_performance --suite major_cities
```

### Django Test Runner

```bash
# Run specific test methods
python manage.py test search.tests.test_nominatim_performance.NominatimPerformanceTest.test_quick_performance
python manage.py test search.tests.test_nominatim_performance.NominatimPerformanceTest.test_language_script_support

# Run full test class
python manage.py test search.tests.test_nominatim_performance
```

### Advanced Options

```bash
# Concurrent load testing
python manage.py test_nominatim_performance --concurrent --workers 50

# Language and script support testing
python manage.py test_nominatim_performance --language-support

# Custom Nominatim URL
python manage.py test_nominatim_performance --nominatim-url http://localhost:8080 --quick

# Custom output directory
python manage.py test_nominatim_performance --all --output-dir /path/to/results
```

## Test Suites Available

| Suite Name | Description | Query Count | Focus Area |
|------------|-------------|-------------|------------|
| `major_cities` | Global cities in multiple scripts | 50+ | Language support, accuracy |
| `street_addresses` | International address formats | 30+ | Address parsing, completeness |
| `postcodes` | ZIP codes and postal codes | 25+ | Postcode recognition |
| `natural_language` | Complex contextual queries | 40+ | Natural language processing |
| `fuzzy_matching` | Misspelled and partial queries | 25+ | Fuzzy matching capability |
| `ambiguous_names` | Places with same names | 30+ | Disambiguation logic |
| `administrative` | States, provinces, regions | 20+ | Administrative boundaries |
| `natural_features` | Mountains, rivers, lakes | 15+ | Natural feature recognition |
| `transportation` | Airports, stations, codes | 15+ | Transportation hubs |

## Output and Reports

### JSON Results
Each test generates detailed JSON results:
```json
{
  "suite_name": "Quick Performance",
  "summary": {
    "total_queries": 8,
    "successful_queries": 7,
    "success_rate": 0.875,
    "avg_response_time_ms": 156.3,
    "avg_accuracy_score": 0.89
  },
  "individual_results": [...],
  "failed_queries": [...],
  "slowest_queries": [...]
}
```

### HTML Report
Comprehensive HTML report with:
- Executive summary with key metrics
- Performance comparison tables
- Service routing recommendations
- Visual charts and graphs

### Analysis Files
- `comprehensive_analysis.json`: Cross-suite performance analysis
- `test_summary.md`: Human-readable summary
- Individual suite files: `suite_*.json`

## Performance Targets

| Query Type | Target Response Time | Accuracy Goal |
|------------|---------------------|---------------|
| Simple cities | < 100ms | > 95% |
| Street addresses | < 300ms | > 85% |
| Postcodes | < 200ms | > 90% |
| Natural language | < 500ms | > 70% |
| Fuzzy matching | < 800ms | > 60% |

## Architecture

### Core Components

1. **`NominatimTestClient`**: Enhanced client with timing measurement
2. **`NominatimTestAnalyzer`**: Advanced result analysis and scoring
3. **`NominatimComprehensiveTestSuite`**: Main test orchestrator
4. **`TestMetrics`**: Comprehensive metrics collection
5. **Test Data Modules**: Curated query datasets

### Key Features

- **Concurrent Testing**: Multi-threaded load testing
- **Intelligent Scoring**: Multi-dimensional accuracy assessment
- **Language Support**: Unicode and script handling validation
- **Error Handling**: Robust timeout and retry mechanisms
- **Comprehensive Reporting**: JSON, HTML, and Markdown outputs

## Integration with Service Router

The test results directly inform the intelligent service router design:

### Routing Decisions Based on Test Results

```python
def route_query(query):
    # Based on test performance data
    if is_simple_city(query):
        return 'local_gazetteer'  # Fast: 20-50ms
    elif is_street_address(query):
        return 'nominatim'        # Better parsing: 150-300ms
    elif is_postcode(query):
        return 'nominatim'        # Excellent: 100-200ms
    else:
        return 'parallel_both'    # Best of both < 300ms
```

### Performance-Driven Optimizations
- **Caching Strategy**: Cache fast queries (5min), slow queries (1hr)
- **Timeout Configuration**: Service-specific timeouts based on test data
- **Fallback Logic**: Automatic fallback for failed services
- **Quality Scoring**: Confidence-based result selection

## Monitoring and Continuous Testing

### Automated Testing
Set up automated performance regression testing:
```bash
# Daily performance check
0 6 * * * /path/to/manage.py test_nominatim_performance --quick

# Weekly comprehensive test
0 2 * * 0 /path/to/manage.py test_nominatim_performance --all
```

### Performance Alerts
Monitor key metrics:
- Response time degradation > 50%
- Accuracy drop > 10%
- Error rate increase > 5%
- Service availability < 95%

## Troubleshooting

### Common Issues

**Nominatim Service Not Available**
```bash
# Check service status
docker ps | grep nominatim
docker logs gis_data_platform-nominatim-1

# Wait for service with custom timeout
python manage.py test_nominatim_performance --wait-for-service 600 --quick
```

**Test Timeouts**
```bash
# Increase timeout for slow queries
python manage.py test_nominatim_performance --timeout 60 --suite natural_language
```

**Memory Issues**
```bash
# Run smaller test suites
python manage.py test_nominatim_performance --suite major_cities
python manage.py test_nominatim_performance --suite postcodes
```

### Debug Mode
Enable verbose output for debugging:
```bash
python manage.py test_nominatim_performance --quick --verbosity 2
```

## Contributing

### Adding New Test Cases
1. Add queries to appropriate dataset in `nominatim_test_data.py`
2. Include expected results and metadata
3. Test locally before committing
4. Update documentation

### Extending Analysis
1. Add new metrics to `TestMetrics` class
2. Implement analysis logic in `NominatimTestAnalyzer`
3. Update report generation
4. Add tests for new functionality

This comprehensive test suite ensures that the Nominatim service meets performance and accuracy requirements for global geocoding operations.