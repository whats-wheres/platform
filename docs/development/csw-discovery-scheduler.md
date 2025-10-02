# CSW Discovery Scheduler

The CSW Discovery Scheduler provides automated, continuous discovery and validation of OGC CSW (Catalog Service for Web) endpoints across the internet. This service scales active discovery by automatically finding new geospatial data sources and integrating them into the harvester ecosystem.

## Overview

The scheduler system consists of several components working together:

- **DiscoveryScheduler**: Core scheduling service that manages automated tasks
- **CSWDiscoveryEngine**: Service for finding and validating CSW endpoints
- **AutoHarvesterFactory**: Factory for generating dynamic harvester configurations
- **Management Commands**: CLI interface for controlling the scheduler

## Features

### Automated Discovery Operations

- **Domain-based Discovery**: Automatically scans domains and subdomains for CSW endpoints
- **Continuous Validation**: Regularly re-validates discovered endpoints to ensure they remain functional
- **Dynamic Configuration**: Automatically generates harvester configurations for valid endpoints
- **Quality Assessment**: Evaluates endpoint quality and reliability before integration

### Scheduling and Management

- **Configurable Intervals**: Set custom intervals for different types of operations
- **Concurrent Processing**: Process multiple endpoints simultaneously with configurable limits
- **Task Monitoring**: Real-time monitoring of running tasks with progress tracking
- **Error Handling**: Robust error handling with retry mechanisms and logging

### Integration

- **Seamless Integration**: Auto-discovered endpoints integrate seamlessly with existing harvesters
- **Registry Support**: Full integration with the HarvesterRegistry system
- **Dynamic Classes**: Runtime generation of harvester classes for discovered endpoints

## Configuration

### Schedule Configuration

```python
from datasets.services.discovery_scheduler import ScheduleConfig

config = ScheduleConfig(
    discovery_interval_hours=24,      # How often to run discovery
    validation_interval_hours=6,      # How often to re-validate endpoints
    config_generation_interval_hours=12, # How often to generate new configs
    max_concurrent_tasks=3,           # Maximum concurrent operations
    domains_per_batch=10,            # Domains to process per batch
    quality_threshold=50,            # Minimum quality score for integration
    enabled=True                     # Enable/disable the scheduler
)
```

### Discovery Domains

The scheduler automatically searches for CSW endpoints using targeted domain keywords:

- `geoportal` - National and regional geoportals
- `geonetwork` - GeoNetwork catalogue instances
- `inspire` - INSPIRE-compliant catalogues
- `csw` - Generic CSW endpoints
- `catalogue` - Metadata catalogues
- `spatial` - Spatial data infrastructures
- `environmental` - Environmental data portals
- `climate` - Climate data repositories

## Usage

### Starting the Scheduler

#### Command Line (Development)
```bash
python manage.py manage_discovery_scheduler start --daemon
```

#### Docker Compose (Production)
```bash
docker-compose -f docker-compose.yml -f docker-compose.scheduler.yml up -d
```

#### Systemd Service (Linux Production)
```bash
sudo systemctl start csw-discovery-scheduler
sudo systemctl enable csw-discovery-scheduler  # Start on boot
```

### Monitoring Operations

#### Check Scheduler Status
```bash
python manage.py manage_discovery_scheduler status --detail
```

#### View Active Tasks
```bash
python manage.py manage_discovery_scheduler status --detail
```

#### Manual Task Scheduling
```bash
# Schedule domain discovery
python manage.py manage_discovery_scheduler schedule-discovery --domains "geoportal,inspire" --wait

# Schedule endpoint validation
python manage.py manage_discovery_scheduler schedule-validation --wait

# Schedule configuration generation
python manage.py manage_discovery_scheduler schedule-config --wait
```

### Stopping the Scheduler

```bash
python manage.py manage_discovery_scheduler stop
```

## Architecture

### Core Components

#### DiscoveryScheduler
The main scheduling service that coordinates all automated operations:

- Manages scheduled task execution
- Handles concurrent processing with thread pool
- Provides task monitoring and cancellation
- Implements configurable scheduling intervals

#### Task Types

1. **Domain Discovery**: Searches for CSW endpoints across internet domains
2. **Endpoint Validation**: Validates discovered endpoints for functionality and quality
3. **Configuration Generation**: Creates harvester configurations for valid endpoints

#### Task Lifecycle

```
Scheduled → Pending → Running → Completed/Failed
                 ↓
             Cancelled (optional)
```

### Database Models

The scheduler integrates with existing CSW discovery models:

- **DiscoveredCSWEndpoint**: Stores discovered endpoint information
- **AutoHarvesterConfig**: Generated harvester configurations
- **EndpointValidationLog**: Validation history and results
- **CSWDiscoveryTask**: Task execution tracking

### Integration Points

#### HarvesterRegistry
Auto-discovered harvesters are automatically integrated into the registry:

```python
from datasets.harvesters.registry import get_harvester_registry

registry = get_harvester_registry()
auto_harvesters = registry.get_auto_discovered_harvesters()
```

#### Management Commands
The scheduler extends the existing management command ecosystem:

- `discover_csw_endpoints` - Manual discovery operations
- `manage_discovery_scheduler` - Scheduler control and monitoring

## Quality Assessment

### Endpoint Quality Scoring

The scheduler evaluates endpoints based on multiple criteria:

- **Availability**: Endpoint responds to requests
- **CSW Compliance**: Properly implements CSW standard
- **Metadata Quality**: Rich, well-structured metadata
- **Geographic Coverage**: Clear geographic scope
- **Update Frequency**: Recent data updates
- **Performance**: Reasonable response times

### Quality Thresholds

- **Minimum Threshold (30)**: Basic CSW functionality
- **Standard Threshold (50)**: Good metadata quality
- **High Quality (70+)**: Excellent endpoints with rich metadata
- **Premium (85+)**: Exceptional endpoints suitable for priority harvesting

## Deployment Options

### Development Environment

Run the scheduler as a background process during development:

```bash
python manage.py manage_discovery_scheduler start --daemon \
  --discovery-interval 24 \
  --validation-interval 6 \
  --max-concurrent 2
```

### Docker Deployment

Use the provided Docker Compose configuration:

```yaml
# In docker-compose.yml
services:
  csw-scheduler:
    extends:
      file: docker-compose.scheduler.yml
      service: csw-scheduler
```

### Production Deployment (Linux)

Use systemd for production deployments:

1. Install the service file:
   ```bash
   sudo cp deployment/systemd/csw-discovery-scheduler.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```

2. Configure environment in `/opt/gis_data_platform/.env`

3. Start and enable:
   ```bash
   sudo systemctl enable --now csw-discovery-scheduler
   ```

## Monitoring and Maintenance

### Health Checks

Monitor scheduler health through multiple channels:

- **Status Commands**: Use management commands for real-time status
- **Log Files**: Monitor application logs for errors and warnings
- **Database Monitoring**: Check task records and endpoint statistics

### Performance Tuning

#### Concurrent Processing
Adjust `max_concurrent_tasks` based on available resources:
- Development: 2-3 tasks
- Production (2 CPU): 3-5 tasks
- Production (4+ CPU): 5-8 tasks

#### Scheduling Intervals
Balance discovery frequency with system load:
- **Frequent Discovery** (6-12 hours): Better coverage, higher load
- **Standard Discovery** (24 hours): Good balance
- **Conservative Discovery** (48-72 hours): Lower load, slower discovery

#### Quality Thresholds
Set appropriate quality thresholds:
- **Development**: 30-40 (more permissive)
- **Production**: 50-60 (balanced)
- **High Standards**: 70+ (selective)

### Troubleshooting

#### Common Issues

**Scheduler Won't Start**
- Check database connectivity
- Verify Django settings
- Review permission and file access

**High Memory Usage**
- Reduce `max_concurrent_tasks`
- Implement task batching
- Monitor for memory leaks

**Slow Discovery**
- Increase concurrent tasks (if resources allow)
- Reduce timeout values
- Implement domain filtering

#### Log Analysis

Monitor key log messages:
```bash
# View scheduler logs
tail -f logs/django.log | grep -i "discovery\|scheduler"

# Check for errors
tail -f logs/django.log | grep -i "error\|warning"
```

## API Integration

### Programmatic Access

Access the scheduler programmatically:

```python
from datasets.services.discovery_scheduler import get_discovery_scheduler

scheduler = get_discovery_scheduler()

# Start scheduler
scheduler.start()

# Check status
status = scheduler.get_status()

# Schedule tasks
task_id = scheduler.schedule_discovery_task(['geoportal', 'inspire'])
```

### Custom Scheduling

Extend the scheduler for custom discovery patterns:

```python
class CustomScheduler(DiscoveryScheduler):
    def custom_discovery_task(self, criteria):
        # Implement custom discovery logic
        pass
```

## Best Practices

### Configuration Management

- Store configuration in environment variables
- Use different configs for development/production
- Document configuration changes

### Resource Management

- Monitor CPU and memory usage
- Set appropriate concurrent task limits
- Implement proper logging rotation

### Error Handling

- Monitor error rates and patterns
- Implement alerting for critical failures
- Regular review of failed endpoints

### Data Quality

- Regular validation of discovered endpoints
- Periodic cleanup of invalid endpoints
- Quality threshold adjustments based on results

## Future Enhancements

### Planned Features

- **Machine Learning**: Quality prediction based on endpoint characteristics
- **Geographic Prioritisation**: Focus discovery on specific regions
- **API Integration**: REST API for external scheduler control
- **Advanced Monitoring**: Metrics dashboard and alerting
- **Cluster Support**: Multi-node scheduler deployment

### Extension Points

The scheduler architecture supports various extensions:

- Custom discovery strategies
- Additional endpoint types (WMS, WFS, etc.)
- External API integrations
- Advanced quality assessment algorithms