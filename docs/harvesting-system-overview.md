# Extensible Harvesting System Overview

This document provides a comprehensive overview of the extensible geospatial data harvesting system implemented for the GIS Data Platform.

## System Purpose

The harvesting system addresses the core requirement: **"Where I could select by region, country etc and then it would fetch everything for that area, regardless of source"** with full extensibility for unlimited future data sources.

### Key Capabilities

- **Regional Harvesting**: Select regions/countries and harvest from all available sources
- **Infinite Extensibility**: Adding new data sources requires zero configuration changes
- **Multi-Interface Support**: Django admin, CLI, and API interfaces (planned)
- **Background Processing**: Non-blocking operations using Celery
- **Comprehensive Monitoring**: Complete audit trails and progress tracking

## User Workflows

### Django Admin Interface

**Primary Use Case**: Interactive harvesting with visual feedback

1. **Navigate**: Django Admin → Datasets → Harvest Regions
2. **Select**: Choose target region(s) using checkboxes
3. **Execute**: Choose from dynamically-generated harvest actions:
   - 🚀 **Quick Harvest (All Sources)** - One-click comprehensive harvesting
   - 📊 **Category-based Actions** - e.g., "Harvest Geoscience Data"
   - ⚙️ **Custom Selection** - Precise harvester and parameter control
4. **Monitor**: Track progress in Regional Harvest Logs

**Example**: Harvesting USGS data for France
```
1. Find France in Western Europe region
2. Select Western Europe region checkbox
3. Action: "📊 Harvest Geoscience Data" 
4. Click "Go"
5. Monitor in Regional Harvest Logs
```

### Command Line Interface

**Primary Use Case**: Automated operations and scripting

```bash
# Harvest all sources for Europe
python manage.py harvest_by_region --region EU --all-harvesters

# Harvest specific sources for countries
python manage.py harvest_by_region --countries "UK,France,Germany" --harvesters usgs,os

# Validate configuration
python manage.py harvest_by_region --region EU --harvesters usgs --dry-run
```

## Technical Architecture

### Core Components

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interfaces                          │
├─────────────────┬─────────────────┬─────────────────────────┤
│  Django Admin   │       CLI       │      API (Future)       │
└─────────────────┴─────────────────┴─────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│              Unified Service Layer                          │
│         (Consistent validation & execution)                 │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│               Background Task System                        │
│            (Celery for non-blocking execution)             │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│              Harvester Registry System                     │
│        (Auto-discovery of harvester classes)               │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                Individual Harvesters                       │
│      USGS    │    OS    │    OSM    │   NASA   │   ...     │
└─────────────────────────────────────────────────────────────┘
```

### Data Models

**HarvestRegion**: Regional definitions with UN M49 standards
- Hierarchical relationships (continent → sub-region → country)
- ISO 3166-1 alpha-3 country code membership
- Geographic boundaries and activation controls

**RegionalHarvestLog**: Complete operation audit trail
- Performance metrics and timing information
- Error details and debugging information
- Celery task integration for progress tracking

## Available Data Sources

### Currently Implemented

| Harvester | Regions | Categories | Authentication |
|-----------|---------|------------|----------------|
| **USGS** | Global | Geoscience, Earthquake, Elevation, Satellite | No |
| **Ordnance Survey** | GBR | Government, Mapping, Boundaries | Yes |
| **OpenStreetMap** | Global (UK focus) | Transport, Boundaries, Infrastructure | No |
| **NASA CMR** | Global | Satellite, Climate, Earth Science | No |

### Auto-Discovery System

The system automatically discovers available harvesters by:
1. Scanning `harvesters/` directory for Python files
2. Finding classes that inherit from `BaseHarvester`
3. Extracting metadata from harvester properties
4. Building registry with capabilities and constraints
5. Generating UI elements dynamically

**Adding New Harvester** (Zero Configuration):
```python
# harvesters/new_source_harvester.py
class NewSourceHarvester(BaseHarvester):
    @property
    def supported_regions(self) -> List[str]:
        return ['EU', 'AS']
    
    @property
    def data_categories(self) -> List[str]:
        return ['environmental', 'climate']
    
    # Implement required methods...
```

Result: Immediately appears in admin actions and CLI options.

## Regional Coverage System

### UN M49 Regional Standards

**Continental Regions**:
- Europe (EU), Asia (AS), Africa (AF)
- North America (NA), South America (SA), Oceania (OC)

**Sub-regional Examples**:
- Western Europe (WE): France, Germany, Belgium, Netherlands, etc.
- Eastern Europe (EE): Poland, Czech Republic, Slovakia, etc.
- South-Eastern Asia (SEA): Thailand, Vietnam, Philippines, etc.

**Special Regions**:
- GLOBAL: Worldwide coverage
- ARCTIC: Arctic Circle countries
- CUSTOM: User-defined regional groupings

### Country Resolution

The system accepts multiple country input formats:
- **ISO 3166-1 alpha-3**: GBR, USA, DEU, FRA (recommended)
- **Common codes**: UK, US, Germany, France
- **Full names**: "United Kingdom", "United States"
- **Mixed formats**: "UK,USA,Germany,FRA"

## Processing Architecture

### Execution Modes

**Synchronous (CLI)**:
- Direct execution with real-time output
- Suitable for interactive use and scripting
- Complete control over timing and resources

**Asynchronous (Admin)**:
- Celery background tasks
- Non-blocking user interface
- Automatic retry logic and error recovery

**Dry Run (Both)**:
- Configuration validation only
- No actual data harvesting
- Identifies issues before execution

### Background Task System

```python
@shared_task(bind=True, max_retries=3)
def harvest_region_task(region_id, countries, harvester_codes, ...):
    # Creates RegionalHarvestLog entry
    # Executes each harvester with regional filtering
    # Aggregates results and updates log
    # Provides comprehensive error handling
```

**Features**:
- Automatic retry with exponential backoff
- Comprehensive error logging
- Progress tracking and status updates
- Task timeout protection (4 hours)

### Regional Filtering

All harvesters automatically respect regional constraints:
- Only datasets covering target countries are processed
- Geographic bounds checking applied automatically
- Country code validation using ISO standards
- Harvester-specific regional capability checking

## Monitoring and Observability

### Django Admin Dashboard

**Harvest Regions List**:
- Region activation status
- Country count and membership
- Recent harvest activity
- Enable/disable controls

**Regional Harvest Logs**:
- Real-time operation status
- Performance metrics (duration, datasets processed)
- Success/failure rates by harvester
- Detailed error messages and debugging info

### Logging and Metrics

**Operation Tracking**:
```
Region: Western Europe (5 countries)
Harvesters: usgs, os, nasa_cmr
Status: Running → Completed
Duration: 08:42
Results: 2,847 discovered, 2,735 updated, 112 failed
Success Rate: 96.1%
```

**Performance Metrics**:
- Datasets per minute processing rate
- API requests made to external sources
- Data volume processed (MB)
- Geographic coverage achieved

## Extensibility and Maintenance

### Zero-Configuration Extension

**Adding Harvester**: Simply create class inheriting `BaseHarvester`
- Auto-discovered by registry system
- Appears immediately in all interfaces
- Metadata drives UI generation automatically

**Adding Region**: Create `HarvestRegion` database record
- Supports hierarchical relationships
- Custom country code membership
- Geographic boundary definitions

### Maintenance Operations

**Background Cleanup**:
```python
# Automatic cleanup tasks
harvest_cleanup_task.delay(days_to_keep=30)       # Remove old logs
harvest_status_check_task.delay()                  # Mark stalled operations
```

**System Health Monitoring**:
- Harvester registry validation
- Celery queue status checking
- Database connection health
- External API availability

## Security and Error Handling

### Data Source Authentication
- Harvester-specific credential management
- API key and OAuth token support
- Secure configuration via Django settings

### Comprehensive Error Handling
- Individual harvester failure isolation
- Automatic retry with intelligent backoff
- Detailed error logging with context
- User-friendly error messages

### Regional Access Control
- Region-level activation controls
- Harvesting enable/disable per region
- Audit trail for all operations

## Future Enhancements

### Planned Features

**API Interface**:
```python
# RESTful harvest endpoints
POST /api/v1/harvest/
{
    "region_id": 123,
    "harvesters": ["usgs", "os"],
    "operation_type": "full_harvest"
}
```

**Advanced Scheduling**:
- Cron-like recurring harvest definitions
- Automatic incremental update scheduling
- Dependency-based harvest orchestration

**Enhanced Monitoring**:
- Real-time progress updates via WebSocket
- Prometheus metrics export
- Email/Slack notification integration

### Integration Opportunities

**External Systems**:
- Message queue integration (RabbitMQ, Apache Kafka)
- Monitoring system integration (Prometheus, Grafana)
- Notification services (email, Slack, webhook)

**Data Quality**:
- Source reliability scoring
- Data freshness tracking
- Automatic quality assessment

## Success Metrics

The system successfully addresses the original requirements:

✅ **Regional Selection**: "Select by region, country etc"  
✅ **Multi-Source**: "Fetch everything for that area, regardless of source"  
✅ **Extensibility**: "Factor in that there will more sources in future"  
✅ **Admin Interface**: "Be able to utilise the admin panel"  
✅ **Scalability**: "What if we have 10s or 100s of sources?"  
✅ **Documentation**: "These new workflows MUST be documented"  

## Getting Started

### For Users (Django Admin)
1. Navigate to Django Admin → Datasets → Harvest Regions
2. Select your target region(s)
3. Choose "🚀 Quick Harvest (All Sources)"
4. Monitor progress in Regional Harvest Logs

### For Developers (Adding Sources)
1. Create new harvester class in `harvesters/`
2. Inherit from `BaseHarvester` and implement required methods
3. Define metadata properties (regions, categories, etc.)
4. Test with CLI: `python manage.py harvest_by_region --list-harvesters`

### For Administrators (CLI Operations)
```bash
# List available options
python manage.py harvest_by_region --list-harvesters

# Start comprehensive harvest
python manage.py harvest_by_region --region EU --all-harvesters --verbose
```

This system provides a robust, scalable foundation for geospatial data harvesting with comprehensive documentation, monitoring, and infinite extensibility.