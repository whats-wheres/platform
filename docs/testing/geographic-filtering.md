# Geographic Filtering Testing

## Overview

The geographic filtering testing suite validates that the BaseHarvester class properly handles geographic filtering across all rollout stages, with particular focus on preventing "NoneType not iterable" errors that occurred when `allowed_countries` and `allowed_bbox` were set to `None` in global mode.

## Background

### The Problem
Prior to the fix, the BaseHarvester's geographic filtering methods would crash with "argument of type 'NoneType' is not iterable" when running in global rollout mode, where both `allowed_countries` and `allowed_bbox` are intentionally set to `None` to disable geographic filtering.

### The Solution
Fixed both `passes_country_filter` and `passes_bbox_filter` methods to handle `None` values gracefully:

1. **Country Filter**: Uses cached `_normalized_allowed_countries` with `(self.allowed_countries or [])` 
2. **Bbox Filter**: Uses defensive validation with proper `None` checking
3. **Rollout Configuration**: `get_rollout_configuration('global')` correctly returns `None` values

## Testing Architecture

### Test Phases

#### Phase 1: Basic Command Tests
Validates that the `test_harvester_configuration` management command runs without crashing in each rollout stage:

```bash
# Global mode (None values)
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=global api python manage.py test_harvester_configuration

# UK-only mode (list values)  
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=uk_only api python manage.py test_harvester_configuration

# Regional Europe mode (list values)
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=regional_europe api python manage.py test_harvester_configuration
```

#### Phase 2: Comprehensive Filtering Tests
Tests detailed filtering scenarios with various options and edge cases:

```bash
# Global mode comprehensive testing
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=global api python manage.py test_harvester_configuration --test-filtering --verbose

# Stage-specific validation
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=uk_only api python manage.py test_harvester_configuration --test-filtering --verify-stage
```

#### Phase 3: Direct Method Testing
Uses standalone Python script to test filtering methods directly without Django management command overhead:

```bash
docker-compose exec api python /app/testing/geographic-filtering/verify_geographic_filtering.py
```

#### Phase 4: Configuration Display
Verifies that configuration display works correctly for each stage:

```bash
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=global api python manage.py test_harvester_configuration --show-config
```

#### Phase 5: Error Pattern Detection  
Specifically checks for elimination of "NoneType not iterable" errors:

```bash
# Should NOT find this error pattern
docker-compose exec -e HARVESTER_ROLLOUT_STAGE=global api python manage.py test_harvester_configuration 2>&1 | grep "NoneType.*not iterable"
```

## Testing Scripts

### `run_comprehensive_tests.sh`
**Purpose**: Master orchestration script that runs all test phases
**Usage**: `./testing/geographic-filtering/run_comprehensive_tests.sh`

**Features**:
- Pre-test setup (Docker status, database connectivity)
- Five comprehensive test phases
- Detailed results summary with pass/fail statistics
- Troubleshooting recommendations on failure
- Colour-coded output for easy reading

### `test_rollout_stages.sh`  
**Purpose**: Tests geographic filtering across all rollout stages
**Usage**: `./testing/geographic-filtering/test_rollout_stages.sh`

**Test Cases**:
- Global mode basic configuration and filtering
- UK-only mode basic configuration and filtering  
- Regional Europe mode basic configuration and filtering
- Stage-specific verification tests
- Backward compatibility validation
- Error pattern detection

### `verify_geographic_filtering.py`
**Purpose**: Standalone verification for direct method testing
**Usage**: `docker exec gis_data_platform-api-1 python /app/testing/geographic-filtering/verify_geographic_filtering.py`

**Test Categories**:
- None value handling in global mode
- Stage-specific filtering behavior
- Edge cases (empty lists, None values, mixed case)
- Performance caching verification  
- Regression/backward compatibility

## Rollout Stage Behavior

### UK-Only Mode (`uk_only`)
- **allowed_countries**: `['GBR']`
- **allowed_bbox**: UK coordinates `[-8.74, 49.84, 1.96, 60.9]`
- **Expected Behavior**: Only UK datasets pass filtering

### Regional Europe Mode (`regional_europe`)  
- **allowed_countries**: List of European country codes
- **allowed_bbox**: European coordinates
- **Expected Behavior**: European datasets pass filtering

### Global Mode (`global`)
- **allowed_countries**: `None` (no country filtering)
- **allowed_bbox**: `None` (no bbox filtering)  
- **Expected Behavior**: All datasets pass filtering (no geographic restrictions)

## Test Scenarios

### Country Filtering Tests
```python
# Test cases for each stage
test_countries = [
    ['GBR'],                    # UK datasets
    ['USA'],                    # US datasets  
    ['FRA'],                    # European datasets
    ['USA', 'GBR', 'FRA'],      # Mixed countries
    []                          # Empty list
]
```

### Bbox Filtering Tests  
```python
# Test bounding boxes
test_bboxes = [
    (-2.0, 50.0, 1.0, 57.0),    # UK coordinates
    (-125.0, 25.0, -65.0, 49.0), # US coordinates
    (-5.0, 42.0, 8.0, 51.0),    # France coordinates
    (0.0, 0.0, 1.0, 1.0)        # Small test box
]
```

### Edge Cases
- Empty country lists and None values
- Mixed case country codes (`['gbr', 'USA', 'Fra']`)
- Invalid bounding box coordinates (inverted, out of range)
- Datasets with missing geographic information

## Expected Results

### Global Mode Results
- All country filters should return `True` (no filtering)
- All bbox filters should return `True` (no filtering)
- No exceptions should be thrown for None values
- Performance should be optimal (cached normalization)

### UK-Only Mode Results
- UK datasets should pass (`True`)
- Non-UK datasets should be filtered out (`False`)
- Bbox filtering should work for UK coordinates
- US and other non-UK coordinates should be filtered

### Regional Europe Mode Results  
- UK and European datasets should pass (`True`)
- Non-European datasets should be filtered out (`False`)
- European bounding boxes should pass filtering
- Non-European coordinates should be filtered

## Running the Tests

### Prerequisites
- Docker containers running (`docker-compose up -d`)
- Database connectivity established
- API container healthy and responsive

### Quick Start
```bash
# Navigate to testing directory
cd testing/geographic-filtering

# Run comprehensive tests (recommended)
./run_comprehensive_tests.sh

# Run stage-specific tests only
./test_rollout_stages.sh

# Run direct method verification
docker exec gis_data_platform-api-1 python /app/testing/geographic-filtering/verify_geographic_filtering.py
```

### Interpreting Results

#### Success Indicators
- All test phases show "PASSED" status
- No "NoneType not iterable" errors found
- Configuration displays correctly for all stages
- Geographic filtering behaves as expected per stage

#### Failure Indicators  
- Any test phase shows "FAILED" status
- "NoneType not iterable" errors detected
- Configuration display issues
- Unexpected filtering behavior

### Troubleshooting Failed Tests

#### Common Issues
1. **Docker not running**: `docker-compose up -d`
2. **Database connectivity**: Check `docker logs gis_data_platform-api-1`
3. **Rate limiting**: Clear Redis cache if needed
4. **Environment variables**: Verify rollout stage settings

#### Debugging Steps
1. Check detailed test output for specific failures
2. Verify BaseHarvester fixes are properly applied
3. Confirm rollout configuration settings
4. Review Docker container logs for additional errors
5. Run individual test phases for detailed debugging

## Integration with Development Workflow

### When to Run These Tests
- **Required**: After any BaseHarvester modifications
- **Recommended**: Before rollout stage changes
- **Debugging**: When investigating geographic filtering issues
- **Pre-deployment**: As part of manual validation checklist

### CI/CD Integration
These tests are designed for **manual execution** rather than automated CI/CD, as they:
- Test Docker environment setup
- Validate rollout stage configurations  
- Require specific environment variable settings
- Perform comprehensive integration testing

### Relationship to Other Tests
- **Django Unit Tests**: Test individual methods and models
- **Frontend Tests**: Test React components and user interactions
- **Geographic Filtering Tests**: Test cross-stage integration and environment setup
- **Deployment Tests**: Test production deployment scenarios

## Maintenance

### Updating Tests
When modifying BaseHarvester or rollout configuration:

1. Update test expectations in scripts
2. Add new test cases for additional functionality
3. Verify test coverage includes new rollout stages
4. Update documentation with new behaviors

### Adding New Rollout Stages
To add support for new rollout stages:

1. Update `test_rollout_stages.sh` with new stage
2. Add stage-specific test cases in `verify_geographic_filtering.py`
3. Update expected behaviors in documentation
4. Test thoroughly across all existing functionality

This testing suite ensures that geographic filtering remains robust and reliable across all rollout stages while preventing regression of the critical None value handling fixes.