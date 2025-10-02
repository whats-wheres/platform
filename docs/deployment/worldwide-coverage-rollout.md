# Worldwide Coverage Rollout Guide

## Overview

The worldwide coverage rollout is a structured, phased approach to expanding the GIS Data Platform from UK-only operations to global geospatial dataset discovery. This guide provides comprehensive procedures for operators to safely execute rollouts, monitor performance, and handle emergency situations.

## Rollout Strategy

### Phase-Based Rollout Approach

The rollout follows a three-phase approach designed to minimise risk and ensure system stability:

1. **Phase 1: UK-Only Mode** (Baseline)
   - Current operational mode
   - Approximately 50,000 datasets
   - Optimised performance and stability
   - Comprehensive monitoring baseline

2. **Phase 2: Regional Europe Mode** (Intermediate)
   - European Union and associated countries
   - Approximately 200,000 datasets
   - Moderate performance impact
   - Extended geographic coverage

3. **Phase 3: Global Mode** (Full Scale)
   - Worldwide dataset discovery
   - 1,000,000+ datasets
   - Maximum resource requirements
   - Complete global coverage

### Success Criteria

Each rollout phase must meet specific success criteria before proceeding:

```yaml
success_criteria:
  min_datasets_processed: 100      # Minimum datasets processed per batch
  max_error_rate: 0.05            # Maximum 5% error rate
  min_processing_rate: 5.0        # Minimum 5 datasets per second
  max_memory_usage_mb: 2048       # Maximum 2GB memory usage
  max_response_time_ms: 1000      # Maximum 1 second API response time
```

## Rollout Commands

### Primary Rollout Command

The `rollout_harvest_mode.py` management command orchestrates rollout operations:

```bash
# Basic rollout to Regional Europe mode
python manage.py rollout_harvest_mode --target-mode=regional_europe

# Rollout with comprehensive monitoring
python manage.py rollout_harvest_mode \
    --target-mode=global \
    --monitor-performance \
    --success-criteria-file=rollout_criteria.json \
    --rollback-on-failure

# Dry run to preview changes (ALWAYS run first)
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --dry-run \
    --verbose
```

### Command Arguments

**Required Arguments:**
- `--target-mode`: Target rollout mode (`uk_only`, `regional_europe`, `global`)

**Optional Arguments:**
- `--dry-run`: Preview changes without executing (MANDATORY for first run)
- `--force`: Skip safety checks and validation (USE WITH EXTREME CAUTION)
- `--monitor-performance`: Enable comprehensive performance monitoring
- `--success-criteria-file`: Path to custom success criteria configuration
- `--rollback-on-failure`: Automatically rollback on failure
- `--batch-size`: Dataset processing batch size (default: 1000)
- `--max-duration`: Maximum rollout duration in seconds (default: 3600)
- `--verbose`: Detailed logging output
- `--notify-webhook`: Webhook URL for rollout notifications

### Pre-Rollout Validation

Always run validation steps before executing rollouts:

```bash
# 1. Validate system capacity
python manage.py validate_system_capacity --target-mode=regional_europe

# 2. Test harvester configuration
python manage.py test_harvester_configuration --mode=regional_europe

# 3. Validate database performance
python manage.py test_database_performance --mode=regional_europe

# 4. Check emergency systems
python manage.py test_emergency_systems
```

## Step-by-Step Rollout Procedures

### Phase 1 to Phase 2 Rollout (UK-Only → Regional Europe)

#### Pre-Rollout Checklist

- [ ] **System Health Check**: Verify all services are healthy and responsive
- [ ] **Database Backup**: Ensure complete database backup within last 24 hours
- [ ] **Capacity Planning**: Confirm adequate resources (4x current memory, 2x CPU)
- [ ] **Monitoring Setup**: Configure enhanced monitoring and alerting
- [ ] **Team Notification**: Notify operations team of planned rollout
- [ ] **Emergency Contacts**: Ensure emergency contact list is current
- [ ] **Rollback Plan**: Review and validate rollback procedures

#### Rollout Execution

```bash
# Step 1: Dry run validation
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --dry-run \
    --verbose

# Expected output validation:
# ✓ Current mode: uk_only
# ✓ Target mode: regional_europe  
# ✓ Configuration changes: 30 European countries
# ✓ Estimated datasets: ~200,000
# ✓ Resource requirements: 1.5GB RAM, 2x CPU
# ✓ Validation passed

# Step 2: Execute rollout with monitoring
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --monitor-performance \
    --rollback-on-failure \
    --notify-webhook="${ROLLOUT_WEBHOOK_URL}"

# Step 3: Monitor rollout progress
tail -f logs/rollout.log

# Step 4: Validate rollout success
python manage.py validate_rollout_success --target-mode=regional_europe
```

#### Post-Rollout Validation

```bash
# 1. Verify configuration
python manage.py show_current_configuration

# 2. Test location search
curl -X GET "http://localhost/api/search/?country=FRA&limit=5"

# 3. Performance validation
python manage.py test_api_performance --duration=300

# 4. Data integrity check
python manage.py validate_dataset_integrity --sample-size=1000
```

### Phase 2 to Phase 3 Rollout (Regional Europe → Global)

#### Enhanced Pre-Rollout Checks

```bash
# Additional capacity validation for global mode
python manage.py validate_global_capacity --check-all

# Database index optimisation
python manage.py optimise_spatial_indexes --mode=global

# Network connectivity validation
python manage.py test_global_connectivity
```

#### Rollout Execution

```bash
# Step 1: Extended dry run with capacity simulation
python manage.py rollout_harvest_mode \
    --target-mode=global \
    --dry-run \
    --simulate-load \
    --verbose

# Step 2: Staged global rollout
python manage.py rollout_harvest_mode \
    --target-mode=global \
    --staged-rollout \
    --monitor-performance \
    --max-duration=7200 \
    --rollback-on-failure

# Step 3: Monitor with enhanced metrics
python manage.py monitor_global_rollout --real-time
```

## Emergency Procedures

### Emergency Lockdown

In case of critical issues during rollout, activate emergency lockdown:

```bash
# Immediate lockdown activation
export HARVESTER_EMERGENCY_LOCKDOWN=true

# Restart services to apply lockdown
docker-compose restart api

# Verify lockdown status
python manage.py show_emergency_status
```

**Emergency lockdown effects:**
- Immediately forces UK-only mode
- Overrides all configuration settings
- Logs emergency activation
- Disables global and regional modes
- Provides maximum system stability

### Rollback Procedures

#### Automatic Rollback

The system can automatically rollback on failure if configured:

```bash
# Rollout with automatic rollback
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --rollback-on-failure \
    --rollback-criteria=performance,errors,memory
```

#### Manual Rollback

```bash
# Immediate rollback to previous mode
python manage.py rollback_harvest_datasets \
    --target-mode=uk_only \
    --confirm

# Rollback with dataset visibility restoration
python manage.py rollback_harvest_datasets \
    --target-mode=uk_only \
    --restore-visibility \
    --confirm

# Undo rollback (restore previous state)
python manage.py rollback_harvest_datasets \
    --target-mode=regional_europe \
    --undo \
    --confirm
```

### Emergency Stop Procedures

```bash
# 1. Stop all harvesting operations
python manage.py stop_all_harvesters --immediate

# 2. Activate emergency lockdown
export HARVESTER_EMERGENCY_LOCKDOWN=true

# 3. Restart API services
docker-compose restart api

# 4. Validate system stability
python manage.py health_check --comprehensive

# 5. Notify operations team
python manage.py send_emergency_notification \
    --type=emergency_stop \
    --message="Emergency stop activated due to rollout issues"
```

## Monitoring and Metrics

### RolloutMetricsCollector

The system provides comprehensive rollout monitoring:

```python
from datasets.utils.rollout_metrics import create_rollout_metrics_collector

# Initialize metrics collection
collector = create_rollout_metrics_collector('regional_europe_rollout')
collector.start()

try:
    # Execute rollout operations
    perform_rollout()
    
    # Record rollout stages
    collector.record_stage_transition('preparation', 'execution', True)
    collector.record_stage_transition('execution', 'validation', True)
    collector.record_stage_transition('validation', 'completion', True)
    
finally:
    collector.stop()
    
# Generate rollout report
final_report = collector.get_final_report()
print(f"Rollout duration: {final_report['total_duration_seconds']}s")
print(f"Success rate: {final_report['rollout_statistics']['successful_transitions']}")
```

### Key Metrics to Monitor

**Performance Metrics:**
- Datasets processed per second
- API response times
- Memory usage trends
- CPU utilisation
- Database query performance

**Error Metrics:**
- Error rates per harvester
- Failed dataset processing
- API endpoint failures
- Timeout occurrences
- Configuration validation failures

**Capacity Metrics:**
- Available memory
- Disk space usage
- Network bandwidth utilisation
- Database connection pools
- Background job queues

### Monitoring Commands

```bash
# Real-time rollout monitoring
python manage.py monitor_rollout --real-time --mode=regional_europe

# Performance metrics dashboard
python manage.py rollout_dashboard --port=8080

# Export rollout metrics
python manage.py export_rollout_metrics \
    --format=json \
    --output=rollout_metrics_$(date +%Y%m%d).json

# Generate rollout report
python manage.py generate_rollout_report \
    --rollout-id=regional_europe_20240115 \
    --format=pdf \
    --output=reports/
```

## Configuration Management

### Environment Variables

Key environment variables for rollout operations:

```bash
# Primary rollout configuration
export HARVESTER_ROLLOUT_STAGE=uk_only
export HARVESTER_EMERGENCY_LOCKDOWN=false

# Performance configuration
export ROLLOUT_MIN_DATASETS_PROCESSED=100
export ROLLOUT_MAX_ERROR_RATE=0.05
export ROLLOUT_MIN_PROCESSING_RATE=5.0
export ROLLOUT_MAX_MEMORY_USAGE_MB=2048

# Monitoring configuration
export ROLLOUT_MONITORING_ENABLED=true
export ROLLOUT_METRICS_RETENTION_DAYS=30
export ROLLOUT_NOTIFICATION_WEBHOOK=https://hooks.slack.com/services/...

# Regional Europe configuration
export HARVESTER_REGIONAL_EUROPE_COUNTRIES=GBR,IRL,FRA,DEU,ITA,ESP,PRT,NLD,BEL,LUX,AUT,CHE,DNK,SWE,NOR,FIN,POL,CZE,SVK,HUN,SVN,HRV,BGR,ROU,GRC,CYP,MLT,EST,LVA,LTU
export HARVESTER_REGIONAL_EUROPE_BBOX=-25.0,34.0,45.0,72.0
```

### Configuration Validation

```bash
# Validate current configuration
python manage.py validate_rollout_configuration

# Test configuration changes
python manage.py test_configuration_change \
    --from-mode=uk_only \
    --to-mode=regional_europe \
    --simulate

# Validate environment variables
python manage.py validate_environment_variables --rollout-mode=regional_europe
```

### Hot Configuration Reloading

```bash
# Reload harvester configuration without restart
python manage.py reload_harvester_configuration --mode=regional_europe

# Validate configuration reload
python manage.py test_configuration_reload --verify-all
```

## Best Practices

### Operational Best Practices

1. **Always Use Dry Run First**
   ```bash
   # Never skip dry run validation
   python manage.py rollout_harvest_mode --target-mode=regional_europe --dry-run
   ```

2. **Schedule During Low Traffic**
   - Perform rollouts during maintenance windows
   - Monitor traffic patterns and user activity
   - Coordinate with stakeholders on timing

3. **Comprehensive Backup Strategy**
   ```bash
   # Database backup before rollout
   pg_dump gis_platform > backup_pre_rollout_$(date +%Y%m%d_%H%M%S).sql
   
   # Configuration backup
   cp -r gis_data_platform/api/gis_project/settings.py \
        backups/settings_pre_rollout_$(date +%Y%m%d_%H%M%S).py
   ```

4. **Progressive Resource Scaling**
   - Scale resources before rollout initiation
   - Monitor resource usage throughout rollout
   - Maintain resource headroom for unexpected peaks

5. **Team Communication**
   - Notify all relevant teams before rollout
   - Maintain communication channels during rollout
   - Document all actions and decisions

### Performance Optimisation

1. **Database Preparation**
   ```sql
   -- Pre-rollout database optimisation
   VACUUM ANALYZE datasets_dataset;
   REINDEX INDEX CONCURRENTLY idx_dataset_countries_gin;
   UPDATE pg_stat_statements_reset();
   ```

2. **Memory Management**
   - Monitor memory usage patterns
   - Configure appropriate batch sizes
   - Use memory profiling tools during rollout

3. **Connection Pooling**
   ```bash
   # Optimise database connections for rollout
   export DATABASE_POOL_SIZE=20
   export DATABASE_MAX_OVERFLOW=10
   export DATABASE_POOL_RECYCLE=3600
   ```

### Safety Protocols

1. **Validation Gates**
   - Each rollout phase must pass validation
   - Automatic rollback on validation failure
   - Manual approval for critical transitions

2. **Circuit Breakers**
   ```python
   # Example circuit breaker configuration
   CIRCUIT_BREAKER_CONFIG = {
       'failure_threshold': 5,
       'timeout_duration': 60,
       'expected_exception': HarvesterException
   }
   ```

3. **Health Monitoring**
   ```bash
   # Continuous health monitoring during rollout
   while true; do
       python manage.py health_check --critical-only
       sleep 30
   done
   ```

## Troubleshooting

### Common Rollout Issues

#### Memory Exhaustion
```bash
# Symptoms: Slow performance, OOM errors
# Solution: Reduce batch size and increase memory limits
python manage.py rollout_harvest_mode \
    --target-mode=regional_europe \
    --batch-size=500 \
    --memory-limit=4096
```

#### Configuration Conflicts
```bash
# Symptoms: Invalid configuration errors
# Solution: Validate and reset configuration
python manage.py validate_configuration --fix-conflicts
python manage.py reset_configuration --mode=uk_only
```

#### Database Performance Issues
```bash
# Symptoms: Slow queries, timeouts
# Solution: Optimise indexes and queries
python manage.py optimise_rollout_indexes --mode=regional_europe
python manage.py analyse_slow_queries --during-rollout
```

#### Network Connectivity Issues
```bash
# Symptoms: External service timeouts
# Solution: Test connectivity and adjust timeouts
python manage.py test_external_connectivity --verbose
python manage.py adjust_harvester_timeouts --increase-by=50
```

### Diagnostic Commands

```bash
# Rollout health check
python manage.py diagnose_rollout_health --comprehensive

# Performance analysis
python manage.py analyse_rollout_performance --since=1h

# Configuration diagnostics
python manage.py diagnose_configuration_issues --mode=regional_europe

# Resource usage analysis
python manage.py analyse_resource_usage --during-rollout
```

### Recovery Procedures

#### Failed Rollout Recovery
```bash
# 1. Stop current rollout
python manage.py stop_rollout --immediate

# 2. Assess system state
python manage.py assess_rollout_failure --detailed

# 3. Execute recovery
python manage.py recover_from_failed_rollout \
    --target-mode=uk_only \
    --verify-integrity

# 4. Validate recovery
python manage.py validate_recovery --comprehensive
```

#### Data Integrity Recovery
```bash
# Detect data inconsistencies
python manage.py detect_data_inconsistencies --post-rollout

# Repair corrupted datasets
python manage.py repair_dataset_integrity \
    --mode=regional_europe \
    --verify-repairs

# Rebuild search indexes
python manage.py rebuild_search_indexes --mode=regional_europe
```

## Maintenance Windows

### Scheduled Maintenance

Rollouts should be performed during designated maintenance windows:

**Recommended Schedule:**
- **UK-Only → Regional Europe**: 2-hour window, off-peak hours
- **Regional Europe → Global**: 4-hour window, extended maintenance period
- **Emergency Rollbacks**: Any time with appropriate notifications

**Pre-Maintenance Checklist:**
- [ ] Stakeholder notifications sent (24 hours prior)
- [ ] Backup procedures completed
- [ ] Team availability confirmed
- [ ] Emergency procedures reviewed
- [ ] Monitoring systems active
- [ ] Rollback plans validated

**Post-Maintenance Activities:**
- [ ] Performance validation completed
- [ ] Success criteria verified
- [ ] Documentation updated
- [ ] Team debriefing conducted
- [ ] Lessons learned documented
- [ ] Next maintenance window planned

This comprehensive rollout guide provides operators with detailed procedures for safely executing worldwide coverage rollouts while maintaining system stability and performance. For additional technical details, refer to the [Harvester Configuration Documentation](../configuration/harvester-configuration.md) and [Troubleshooting Guide](troubleshooting-worldwide-coverage.md).