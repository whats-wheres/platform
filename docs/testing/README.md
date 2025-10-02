# Testing Directory

This directory contains development and validation testing tools for the GIS Data Platform.

## Directory Structure

### `geographic-filtering/`
Testing tools for geographic filtering functionality across different rollout stages.

**Purpose**: Validates that the BaseHarvester geographic filtering methods work correctly across all rollout stages (uk_only, regional_europe, global), particularly ensuring that None value handling prevents "NoneType not iterable" errors.

**Scripts**:
- `run_comprehensive_tests.sh` - Master test orchestration script
- `test_rollout_stages.sh` - Tests filtering across all rollout stages  
- `verify_geographic_filtering.py` - Standalone verification script for direct method testing

**When to Use**:
- After BaseHarvester changes
- Before rollout stage changes
- During debugging of geographic filtering issues
- Pre-deployment validation
- Development environment setup verification

**Quick Start**:
```bash
# Run all geographic filtering tests
cd testing/geographic-filtering
./run_comprehensive_tests.sh

# Test specific rollout stages
./test_rollout_stages.sh

# Direct method verification
docker exec gis_data_platform-api-1 python /app/testing/geographic-filtering/verify_geographic_filtering.py
```

## Integration with Development Workflow

### Development Testing
These tools are designed for **manual testing** and **validation** rather than automated CI/CD:

1. **Local Development** - Verify changes work before committing
2. **Environment Validation** - Confirm Docker setup is correct
3. **Stage Testing** - Verify behaviour in different rollout stages
4. **Debugging** - Investigate geographic filtering issues

### Pre-Deployment Validation
Include geographic filtering validation as part of manual pre-deployment checklist:

1. Run comprehensive tests in target environment
2. Verify all rollout stages work correctly
3. Confirm no "NoneType not iterable" errors
4. Validate stage-specific filtering behaviour

## Relationship to Other Testing

### Existing Test Infrastructure
- **Django Tests**: `python manage.py test` - Unit and integration tests
- **Frontend Tests**: `npm test` - React component tests
- **API Testing**: Direct curl commands for endpoint validation

### This Testing Directory
- **Manual Validation Tools** - Ad-hoc testing and verification
- **Environment Testing** - Docker and configuration validation  
- **Regression Testing** - Verify fixes don't break existing functionality
- **Stage Testing** - Rollout stage specific validation

## Usage Guidelines

### When to Run Geographic Filtering Tests
- **Required**: After modifying BaseHarvester or rollout configuration
- **Recommended**: Before changing rollout stages in any environment
- **Debugging**: When investigating geographic filtering issues
- **Validation**: As part of pre-deployment manual checklist

### Test Execution Requirements
- Docker containers must be running
- Database connectivity required
- Internet access for external API calls (if applicable)
- Sufficient Docker resources for test execution

### Expected Test Duration
- **Comprehensive Tests**: 5-10 minutes
- **Stage Tests**: 2-5 minutes per stage
- **Direct Verification**: 1-2 minutes

## Quality Standards

All testing scripts follow project quality standards:

- **Error Handling**: Comprehensive error detection and graceful degradation
- **Logging**: Colour-coded output with clear pass/fail indicators
- **Documentation**: Inline comments and comprehensive help text
- **British English**: Consistent spelling and terminology
- **Docker Compatibility**: Support for both Docker Compose V1 and V2

## Troubleshooting

### Common Issues
1. **Docker not running**: Ensure `docker-compose up -d` has been executed
2. **Database connectivity**: Check API container logs for connection issues
3. **Permission errors**: Ensure scripts have execution permissions
4. **Port conflicts**: Verify no other services using required ports

### Getting Help
- Check script output for specific error messages
- Review Docker container logs: `docker logs gis_data_platform-api-1`
- Verify environment variables are set correctly
- Ensure all services are healthy: `docker-compose ps`

For detailed documentation on specific testing areas, see the corresponding documentation in `docs/testing/`.