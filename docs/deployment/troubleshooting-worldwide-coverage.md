# Troubleshooting Worldwide Coverage

## Overview

This troubleshooting guide provides comprehensive diagnostic procedures and solutions for common issues encountered during worldwide coverage operations. The guide covers rollout failures, performance problems, configuration issues, and data quality concerns with step-by-step resolution procedures.

## Common Issues and Solutions

### Harvester Configuration Problems

#### Issue: Invalid Geographic Mode Configuration

**Symptoms:**
- `ValueError: Unknown rollout stage: invalid_mode`
- Configuration validation failures
- Harvesters failing to initialize

**Diagnostic Commands:**
```bash
# Check current configuration
python manage.py show_current_configuration --detailed

# Validate configuration
python manage.py validate_harvester_configuration --mode=all
```

**Solution:**
```bash
# 1. Verify environment variables
echo "Current rollout stage: $HARVESTER_ROLLOUT_STAGE"
echo "Current geo mode: $HARVESTER_DEFAULT_GEO_MODE"

# 2. Set correct values
export HARVESTER_ROLLOUT_STAGE=uk_only  # Valid: uk_only, regional_europe, global
export HARVESTER_DEFAULT_GEO_MODE=uk_only

# 3. Restart services
docker-compose restart api

# 4. Validate fix
python manage.py validate_harvester_configuration --mode=uk_only
```

#### Issue: Country Code Format Conflicts

**Symptoms:**
- `Invalid country code: GB (expected ISO-3)`
- Geographic filtering failures
- Dataset visibility issues

**Diagnostic Commands:**
```bash
# Check country code configuration
python manage.py show_country_configuration --validate-format

# List datasets with invalid country codes
python manage.py audit_country_codes --show-invalid
```

**Solution:**
```bash
# 1. Update environment variables to use ISO-3 codes
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR,IRL,FRA  # Use ISO-3, not ISO-2

# 2. Migrate existing data
python manage.py migrate_country_codes --from-iso2-to-iso3 --confirm

# 3. Validate migration
python manage.py validate_country_codes --comprehensive
```

#### Issue: Bounding Box Validation Errors

**Symptoms:**
- `ValueError: west>=east or south>=north in bbox`
- Geographic filtering not working
- Spatial queries returning empty results

**Diagnostic Commands:**
```bash
# Validate bounding box configuration
python manage.py validate_bbox_configuration --show-details

# Test spatial queries
python manage.py test_spatial_queries --bbox-test
```

**Solution:**
```bash
# 1. Check coordinate order (must be: west,south,east,north)
export HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0

# 2. Validate coordinate ranges
python manage.py validate_bbox_coordinates --fix-issues

# 3. Test corrected configuration
python manage.py test_harvester_configuration --bbox-validation
```

### Geographic Filtering Issues

#### Issue: Datasets Not Appearing in Expected Geographic Mode

**Symptoms:**
- UK datasets not visible in Regional Europe mode
- European datasets not visible in Global mode
- Empty search results for valid locations

**Diagnostic Commands:**
```bash
# Check dataset geographic metadata
python manage.py audit_dataset_geography --mode=regional_europe --sample-size=100

# Validate country detection
python manage.py validate_country_detection --dataset-id=12345

# Test geographic filtering
python manage.py test_geographic_filtering --location="London" --radius=50
```

**Solution:**
```bash
# 1. Check harvester configuration inheritance
python manage.py debug_configuration_inheritance --harvester=usgs --verbose

# 2. Rebuild geographic metadata
python manage.py rebuild_geographic_metadata --mode=regional_europe --batch-size=1000

# 3. Rerun country detection
python manage.py detect_dataset_countries --missing-only --validate

# 4. Validate fix
python manage.py test_dataset_visibility --mode=regional_europe --location="Paris"
```

#### Issue: Inaccurate Country Detection

**Symptoms:**
- Datasets assigned to wrong countries
- Missing country assignments
- Incorrect geographic filtering results

**Diagnostic Commands:**
```bash
# Analyze country detection accuracy
python manage.py analyze_country_detection_accuracy --sample-size=1000

# Check spatial-country mapping
python manage.py validate_country_boundaries --verbose

# Test specific dataset
python manage.py diagnose_dataset_geography --dataset-id=12345
```

**Solution:**
```bash
# 1. Update country boundary data
python manage.py update_country_boundaries --source=natural-earth

# 2. Rerun country detection with improved algorithm
python manage.py detect_dataset_countries \
    --algorithm=improved \
    --confidence-threshold=0.8 \
    --verify-results

# 3. Manual correction for problematic datasets
python manage.py correct_dataset_countries \
    --dataset-id=12345 \
    --countries=GBR,IRL \
    --reason="Manual correction after boundary update"
```

### Performance Problems

#### Issue: Memory Exhaustion During Rollouts

**Symptoms:**
- `OutOfMemory` errors during rollouts
- API responses becoming slow
- Database connection timeouts
- High memory usage alerts

**Diagnostic Commands:**
```bash
# Monitor memory usage
python manage.py monitor_memory_usage --duration=300 --interval=10

# Analyze memory consumption patterns
python manage.py analyze_memory_patterns --during-rollout

# Check for memory leaks
python manage.py detect_memory_leaks --comprehensive
```

**Solution:**
```bash
# 1. Reduce batch sizes
export HARVESTER_DEFAULT_BATCH_SIZE=500  # Reduce from 1000
export HARVESTER_USGS_BATCH_SIZE=250     # Reduce USGS batch size

# 2. Increase memory limits
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# 3. Enable memory monitoring
export ROLLOUT_MONITORING_ENABLED=true
export ROLLOUT_MAX_MEMORY_USAGE_MB=4096

# 4. Restart with new configuration
docker-compose restart api

# 5. Monitor improvement
python manage.py monitor_rollout --real-time --memory-focus
```

#### Issue: Slow Database Performance

**Symptoms:**
- Query timeouts
- Slow API response times
- High database CPU usage
- Spatial queries taking >5 seconds

**Diagnostic Commands:**
```bash
# Analyze slow queries
python manage.py analyze_slow_queries --threshold=1000ms --limit=20

# Check index usage
python manage.py check_index_usage --spatial-focus

# Monitor database performance
python manage.py monitor_database_performance --duration=300
```

**Solution:**
```bash
# 1. Rebuild spatial indexes
python manage.py rebuild_spatial_indexes --concurrent --verbose

# 2. Update database statistics
python manage.py update_database_statistics --analyze-all

# 3. Optimize query patterns
python manage.py optimize_spatial_queries --mode=regional_europe

# 4. Monitor improvement
python manage.py benchmark_database_performance --compare-before-after
```

#### Issue: API Response Time Degradation

**Symptoms:**
- Response times >2 seconds
- Timeout errors for location searches
- Poor user experience
- Load balancer health check failures

**Diagnostic Commands:**
```bash
# Profile API performance
python manage.py profile_api_performance --endpoint=/api/search/ --duration=300

# Analyze response time distribution
python manage.py analyze_response_times --percentiles=50,90,95,99

# Check caching effectiveness
python manage.py analyze_cache_performance --location-search
```

**Solution:**
```bash
# 1. Enable and configure caching
export LOCATION_CACHE_TIMEOUT=1800
export SPATIAL_QUERY_CACHE_TIMEOUT=900

# 2. Optimize database queries
python manage.py optimize_location_search_queries

# 3. Enable query result caching
export ENABLE_QUERY_RESULT_CACHING=true

# 4. Scale API instances
docker-compose up --scale api=3

# 5. Monitor improvement
python manage.py monitor_api_performance --real-time
```

### Rollout Failures

#### Issue: Failed Rollout with Automatic Rollback

**Symptoms:**
- Rollout terminated unexpectedly
- System automatically reverted to previous mode
- Error logs showing validation failures
- Emergency lockdown activated

**Diagnostic Commands:**
```bash
# Analyze rollout failure
python manage.py analyze_rollout_failure --rollout-id=regional_europe_20240115

# Check system state after rollback
python manage.py assess_system_state_post_rollback --detailed

# Review rollback logs
python manage.py review_rollback_logs --since=1h --errors-only
```

**Solution:**
```bash
# 1. Identify root cause
python manage.py diagnose_rollout_failure --comprehensive --rollout-id=regional_europe_20240115

# 2. Address specific issues (example: capacity)
# Increase resources
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# 3. Validate system readiness
python manage.py validate_system_readiness --target-mode=regional_europe

# 4. Retry rollout with monitoring
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --monitor-performance \
    --rollback-on-failure \
    --enhanced-logging

# 5. Monitor progress closely
python manage.py monitor_rollout --real-time --alert-on-issues
```

#### Issue: Configuration Rollout Conflicts

**Symptoms:**
- Configuration validation errors during rollout
- Harvester initialization failures
- Inconsistent geographic filtering
- Service startup failures

**Diagnostic Commands:**
```bash
# Check configuration conflicts
python manage.py detect_configuration_conflicts --verbose

# Validate configuration consistency
python manage.py validate_configuration_consistency --all-harvesters

# Check environment variable conflicts
python manage.py audit_environment_variables --rollout-context
```

**Solution:**
```bash
# 1. Reset configuration to known good state
python manage.py reset_configuration --mode=uk_only --confirm

# 2. Apply configuration changes incrementally
python manage.py apply_configuration_changes \
    --target-mode=regional_europe \
    --incremental \
    --validate-each-step

# 3. Validate configuration at each step
python manage.py validate_incremental_configuration --step-by-step

# 4. Complete rollout
python manage.py complete_incremental_rollout --target-mode=regional_europe
```

## Monitoring and Diagnostics

### HarvestMonitor Usage and Metrics Interpretation

#### Real-time Monitoring Setup

```python
from datasets.utils.harvest_monitor import HarvestMonitor

# Initialize comprehensive monitoring
monitor = HarvestMonitor('global_rollout_monitoring')
monitor.start()

# Configure monitoring parameters
monitor.set_alert_thresholds({
    'max_error_rate': 0.05,           # 5% error rate threshold
    'min_processing_rate': 5.0,       # 5 datasets per second minimum
    'max_memory_usage_mb': 4096,      # 4GB memory limit
    'max_response_time_ms': 2000      # 2 second response time limit
})

# Enable real-time alerts
monitor.enable_alerts({
    'email_recipients': ['ops-team@company.com'],
    'slack_webhook': 'https://hooks.slack.com/services/...',
    'alert_frequency': 'immediate'  # immediate, batched, or periodic
})
```

#### Key Metrics to Monitor

**Performance Metrics:**
```bash
# Processing rate monitoring
python manage.py monitor_processing_rate --real-time --threshold=5.0

# Memory usage tracking
python manage.py monitor_memory_usage --alert-threshold=4096MB

# Response time monitoring
python manage.py monitor_response_times --percentile=95 --threshold=2000ms
```

**Error Rate Analysis:**
```bash
# Monitor error patterns
python manage.py analyze_error_patterns --window=1h --group-by=type

# Track error rate trends
python manage.py track_error_rate_trends --duration=24h --alert-threshold=5%

# Identify error sources
python manage.py identify_error_sources --top=10 --include-traces
```

**Capacity Metrics:**
```bash
# Database connection monitoring
python manage.py monitor_database_connections --alert-threshold=80%

# Disk usage monitoring
python manage.py monitor_disk_usage --path=/var/lib/postgresql/data --threshold=90%

# Network bandwidth monitoring
python manage.py monitor_network_bandwidth --interface=eth0 --threshold=80%
```

### Log Analysis for Harvester Operations

#### Structured Log Analysis

```bash
# Extract harvester operation logs
python manage.py extract_harvester_logs \
    --since=2024-01-15T10:00:00 \
    --until=2024-01-15T16:00:00 \
    --harvester=usgs \
    --level=ERROR \
    --format=json

# Analyze log patterns
python manage.py analyze_log_patterns \
    --log-file=harvester_logs.json \
    --detect-anomalies \
    --group-by=error_type

# Generate log summary report
python manage.py generate_log_report \
    --input=harvester_logs.json \
    --format=html \
    --output=log_analysis_report.html
```

#### Common Log Patterns and Meanings

**Successful Operation Patterns:**
```
INFO [harvester.usgs] Starting dataset discovery for regional_europe mode
INFO [harvester.usgs] Processed 1000 datasets, success rate: 98.5%
INFO [harvester.usgs] Geographic filtering: 850 datasets passed country filter
INFO [harvester.usgs] Completed discovery, total datasets: 15,230
```

**Warning Patterns:**
```
WARN [harvester.usgs] High error rate detected: 8.2% (threshold: 5%)
WARN [harvester.usgs] Response time degradation: avg 3.2s (threshold: 2s)
WARN [config] Geographic mode mismatch: harvester=global, system=regional_europe
```

**Error Patterns:**
```
ERROR [harvester.usgs] Failed to resolve location: "Invalid coordinates"
ERROR [harvester.usgs] API request timeout after 60s
ERROR [harvester.usgs] Database connection failed: too many connections
CRITICAL [rollout] Emergency lockdown activated due to system instability
```

### Performance Monitoring During Rollouts

#### Rollout Performance Dashboard

```python
# Real-time rollout monitoring
def setup_rollout_monitoring():
    """Setup comprehensive rollout monitoring dashboard."""
    
    metrics_collector = RolloutMetricsCollector('regional_europe_rollout')
    
    # Configure performance thresholds
    metrics_collector.configure_thresholds({
        'processing_rate_threshold': 5.0,      # datasets per second
        'error_rate_threshold': 0.05,          # 5% maximum error rate
        'memory_usage_threshold': 4096,        # 4GB memory limit
        'response_time_threshold': 2000,       # 2 second response time
        'database_connection_threshold': 80    # 80% of connection pool
    })
    
    # Enable real-time monitoring
    metrics_collector.start_real_time_monitoring()
    
    return metrics_collector
```

#### Performance Benchmarking

```bash
# Before rollout benchmark
python manage.py benchmark_system_performance \
    --duration=300 \
    --output=baseline_performance.json \
    --include-all-metrics

# During rollout monitoring
python manage.py monitor_rollout_performance \
    --baseline=baseline_performance.json \
    --real-time \
    --alert-on-degradation=20%

# Post rollout comparison
python manage.py compare_performance \
    --baseline=baseline_performance.json \
    --current-period=1h \
    --generate-report
```

## Database Maintenance

### Spatial Index Maintenance and Optimisation

#### Index Health Monitoring

```bash
# Check spatial index health
python manage.py check_spatial_index_health --detailed

# Analyze index usage statistics
python manage.py analyze_index_usage --spatial-only --period=7d

# Identify unused or inefficient indexes
python manage.py identify_inefficient_indexes --spatial-focus
```

#### Index Rebuilding Procedures

```bash
# Rebuild spatial indexes (concurrent mode)
python manage.py rebuild_spatial_indexes \
    --concurrent \
    --progress \
    --validate-after

# Rebuild specific indexes
python manage.py rebuild_spatial_indexes \
    --index-name=idx_dataset_geometry \
    --concurrent \
    --validate

# Optimize index configurations
python manage.py optimize_spatial_index_config \
    --analyze-query-patterns \
    --recommend-changes
```

#### Index Performance Testing

```sql
-- Manual index performance testing
EXPLAIN (ANALYZE, BUFFERS) 
SELECT id, title, bbox_west, bbox_south, bbox_east, bbox_north
FROM datasets_dataset 
WHERE geometry && ST_MakeEnvelope(-2.0, 51.0, 1.0, 53.0, 4326)
  AND countries_covered @> ARRAY['GBR']
  AND is_public = true
  AND is_available = true;
```

### Country Detection Accuracy Validation

#### Accuracy Assessment

```bash
# Validate country detection accuracy
python manage.py validate_country_detection_accuracy \
    --sample-size=1000 \
    --confidence-threshold=0.8 \
    --report-format=detailed

# Compare detection methods
python manage.py compare_country_detection_methods \
    --methods=spatial,gazetteer,hybrid \
    --test-dataset=validation_set.json

# Analyze detection confidence distribution
python manage.py analyze_detection_confidence \
    --histogram \
    --output=confidence_distribution.png
```

#### Detection Improvement

```bash
# Update country boundary data
python manage.py update_country_boundaries \
    --source=natural-earth \
    --resolution=10m \
    --validate-geometry

# Retrain detection algorithm
python manage.py retrain_country_detection \
    --training-data=validated_datasets.json \
    --algorithm=improved-spatial \
    --cross-validate

# Apply improved detection
python manage.py apply_improved_country_detection \
    --confidence-threshold=0.9 \
    --batch-size=500 \
    --validate-results
```

### Dataset Cleanup and Data Quality Checks

#### Data Quality Assessment

```bash
# Comprehensive data quality check
python manage.py assess_data_quality \
    --include-spatial \
    --include-temporal \
    --include-metadata \
    --report-format=html

# Identify data quality issues
python manage.py identify_data_quality_issues \
    --severity-threshold=medium \
    --group-by=issue-type \
    --output=quality_issues.json

# Validate dataset completeness
python manage.py validate_dataset_completeness \
    --required-fields=title,description,bbox \
    --optional-fields=temporal_start,temporal_end \
    --report-missing
```

#### Data Cleanup Procedures

```bash
# Clean duplicate datasets
python manage.py clean_duplicate_datasets \
    --similarity-threshold=0.95 \
    --dry-run \
    --report=duplicate_analysis.json

# Remove invalid datasets
python manage.py remove_invalid_datasets \
    --criteria=invalid-geometry,missing-metadata \
    --confirm \
    --backup-before-removal

# Normalize metadata fields
python manage.py normalize_metadata_fields \
    --fields=title,description,keywords \
    --apply-standards=iso19115 \
    --validate-after
```

## Emergency Procedures

### Emergency Lockdown Activation

#### Lockdown Trigger Conditions

```bash
# Automatic lockdown triggers
export EMERGENCY_LOCKDOWN_TRIGGERS="error_rate>10%,memory_usage>8GB,response_time>5s"

# Monitor for emergency conditions
python manage.py monitor_emergency_conditions \
    --real-time \
    --auto-lockdown \
    --notify-ops-team
```

#### Manual Emergency Lockdown

```bash
# Immediate emergency lockdown
export HARVESTER_EMERGENCY_LOCKDOWN=true

# Restart services to apply lockdown
docker-compose restart api

# Verify lockdown status
python manage.py verify_emergency_lockdown_status --comprehensive

# Notify stakeholders
python manage.py send_emergency_notification \
    --type=lockdown_activated \
    --recipients=all \
    --include-status-report
```

#### Lockdown Recovery Procedures

```bash
# Assess system state during lockdown
python manage.py assess_lockdown_system_state --detailed

# Identify and resolve root cause
python manage.py diagnose_emergency_cause --comprehensive

# Validate system readiness for lockdown release
python manage.py validate_lockdown_release_readiness

# Release lockdown (only when safe)
export HARVESTER_EMERGENCY_LOCKDOWN=false
docker-compose restart api

# Monitor post-lockdown stability
python manage.py monitor_post_lockdown_stability --duration=1800
```

### Rapid Rollback to UK-Only Mode

#### Immediate Rollback

```bash
# Emergency rollback to UK-only mode
python manage.py emergency_rollback \
    --target-mode=uk_only \
    --immediate \
    --skip-validations \
    --notify-stakeholders

# Verify rollback success
python manage.py verify_rollback_success \
    --target-mode=uk_only \
    --comprehensive-check

# Stabilize system
python manage.py stabilize_system_post_rollback \
    --optimize-performance \
    --clear-problematic-cache
```

#### Rollback Validation

```bash
# Validate dataset visibility after rollback
python manage.py validate_dataset_visibility \
    --mode=uk_only \
    --sample-size=100 \
    --check-geographic-filtering

# Test API functionality
python manage.py test_api_functionality \
    --endpoints=search,location,country \
    --mode=uk_only \
    --comprehensive

# Verify performance metrics
python manage.py verify_performance_metrics \
    --baseline=uk_only_baseline.json \
    --tolerance=10% \
    --duration=300
```

### Service Recovery After Failures

#### Recovery Assessment

```bash
# Assess system damage after failure
python manage.py assess_system_damage \
    --check-database-integrity \
    --check-index-health \
    --check-configuration-consistency \
    --comprehensive-report

# Identify corrupted components
python manage.py identify_corrupted_components \
    --include-datasets \
    --include-indexes \
    --include-configuration \
    --severity-assessment
```

#### Recovery Procedures

```bash
# Database recovery
python manage.py recover_database \
    --repair-corrupted-data \
    --rebuild-damaged-indexes \
    --validate-integrity

# Configuration recovery
python manage.py recover_configuration \
    --reset-to-known-good \
    --validate-settings \
    --test-harvesters

# Service recovery
python manage.py recover_services \
    --restart-failed-components \
    --validate-connectivity \
    --restore-monitoring

# Full system validation
python manage.py validate_system_recovery \
    --comprehensive \
    --performance-test \
    --generate-recovery-report
```

### Incident Response Checklists

#### Critical System Failure Response

**Immediate Actions (0-15 minutes):**
- [ ] Activate emergency lockdown: `export HARVESTER_EMERGENCY_LOCKDOWN=true`
- [ ] Notify operations team and stakeholders
- [ ] Capture system state: `python manage.py capture_system_state --emergency`
- [ ] Stop all harvesting operations: `python manage.py stop_all_harvesters --immediate`
- [ ] Verify UK-only mode activation: `python manage.py verify_emergency_mode`

**Assessment Phase (15-30 minutes):**
- [ ] Assess system damage: `python manage.py assess_system_damage --comprehensive`
- [ ] Identify root cause: `python manage.py diagnose_system_failure --detailed`
- [ ] Document incident: `python manage.py document_incident --auto-generate`
- [ ] Estimate recovery time and impact
- [ ] Update stakeholders with preliminary assessment

**Recovery Phase (30+ minutes):**
- [ ] Execute recovery procedures based on damage assessment
- [ ] Validate each recovery step before proceeding
- [ ] Test system functionality in incremental stages
- [ ] Monitor system stability continuously
- [ ] Plan controlled return to normal operations

**Post-Recovery Phase:**
- [ ] Conduct incident post-mortem
- [ ] Update documentation and procedures
- [ ] Implement preventive measures
- [ ] Schedule follow-up monitoring
- [ ] Update emergency response procedures

This comprehensive troubleshooting guide provides systematic approaches to diagnosing and resolving worldwide coverage issues. For additional technical details, refer to the [Worldwide Coverage Rollout Guide](worldwide-coverage-rollout.md) and [Harvester Configuration Documentation](../configuration/harvester-configuration.md).