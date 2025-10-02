# Harvest System Architecture

This document describes the technical architecture of the extensible harvesting system that provides unified data collection from multiple geospatial sources.

## System Overview

The harvest system is built on a modular, extensible architecture that supports:

- **Dynamic Harvester Discovery**: Auto-detection of harvester classes
- **Unified Service Layer**: Consistent interface across CLI, admin, and API
- **Background Processing**: Non-blocking task execution via Celery
- **Regional Filtering**: UN M49 standards with country-level granularity
- **Infinite Extensibility**: Adding new data sources requires no configuration changes

## Core Components

### 1. Harvester Registry (`harvesters/registry.py`)

**Purpose**: Dynamic discovery and management of harvester classes

**Key Classes**:
```python
@dataclass
class HarvesterInfo:
    """Metadata about a discovered harvester"""
    code: str
    name: str
    description: str
    data_categories: List[str]
    supported_regions: List[str]
    requires_auth: bool
    # ... additional metadata

class HarvesterRegistry:
    """Central registry for harvester discovery and instantiation"""
    
    def _discover_harvesters(self) -> Dict[str, HarvesterInfo]:
        """Auto-discover harvester classes by scanning filesystem"""
        
    def get_harvester_instance(self, code: str, config: Dict) -> BaseHarvester:
        """Create configured harvester instance"""
```

**Discovery Process**:
1. Scans `harvesters/` directory for Python files
2. Imports modules and finds `BaseHarvester` subclasses
3. Extracts metadata from harvester properties
4. Builds registry mapping codes to harvester information
5. Provides instantiation with configuration injection

**Benefits**:
- Zero-configuration harvester addition
- Metadata-driven UI generation  
- Consistent harvester interface
- Runtime validation of harvester capabilities

### 2. Base Harvester (`harvesters/base_harvester.py`)

**Purpose**: Abstract base class defining harvester contract and extensibility metadata

**Key Properties** (for extensibility):
```python
@property
def supported_regions(self) -> List[str]:
    """Regions where this harvester can operate"""
    return ['GLOBAL']

@property
def data_categories(self) -> List[str]:
    """Categories of data this harvester provides"""
    return ['general']

@property
def requires_auth(self) -> bool:
    """Whether this harvester requires authentication"""
    return False

@property
def rate_limits(self) -> Dict[str, Any]:
    """Rate limiting configuration"""
    return {'requests_per_minute': 60}
```

**Core Methods**:
```python
def discover_datasets(self) -> List[Dict[str, Any]]:
    """Discovery of available datasets (must implement)"""
    
def harvest(self, max_results: int = 1000, dry_run: bool = False) -> Dict[str, Any]:
    """Execute harvest operation (must implement)"""
```

### 3. Regional Harvesting Models (`models/regional_harvesting.py`)

**HarvestRegion Model**:
- UN M49 regional code standards
- Hierarchical region relationships (continent → sub-region → country)
- Country membership via ISO 3166-1 alpha-3 codes
- Geographic boundaries (bounding boxes and complex geometries)
- Activation and harvesting enable/disable controls

**RegionalHarvestLog Model**:
- Complete operation audit trail
- Performance metrics and timing
- Error details and debugging information
- Celery task ID integration
- Success/failure statistics

### 4. Unified Service Layer (`services/harvest_service.py`)

**Purpose**: Consistent interface for harvest operations across all application components

**Key Classes**:

```python
class HarvestRequest:
    """Validated harvest request with all parameters"""
    def __init__(self, region_id=None, countries=None, harvester_codes=None, ...):
        self._validate()  # Comprehensive validation
    
class HarvestResult:
    """Structured result from harvest operations"""
    success: bool
    task_id: Optional[str]
    datasets_discovered: int
    # ... metrics and errors

class HarvestService:
    """Main service interface"""
    def execute_harvest(self, request: HarvestRequest) -> HarvestResult:
        """Execute with automatic mode detection (sync/async/dry-run)"""
```

**Execution Modes**:
- **Synchronous**: Direct execution (CLI, testing)
- **Asynchronous**: Celery background tasks (admin interface)
- **Dry Run**: Validation only, no actual harvesting

### 5. Background Tasks (`tasks.py`)

**Purpose**: Celery integration for non-blocking harvest execution

**Key Features**:
- Automatic retry logic (max 3 attempts with exponential backoff)
- Comprehensive error handling and logging
- Integration with RegionalHarvestLog for progress tracking
- Task status monitoring and retrieval

```python
@shared_task(bind=True, max_retries=3)
def harvest_region_task(self, region_id=None, countries=None, ...):
    """Main background harvest task"""
    # Creates log entry, executes harvesters, records results
```

**Support Tasks**:
- `harvest_cleanup_task`: Remove old harvest logs
- `harvest_status_check_task`: Mark stalled operations as failed

### 6. Django Admin Integration (`admin.py`)

**Dynamic Actions System**:

```python
class HarvestActionMixin:
    """Mixin providing dynamic harvest actions"""
    def _add_dynamic_actions(self):
        """Generate actions based on discovered harvesters"""
        # Creates quick actions, category actions, custom selection
```

**Action Types**:
1. **Quick Actions**: "Harvest All Sources" - one-click comprehensive harvesting
2. **Category Actions**: Auto-generated from harvester metadata (e.g., "Harvest Geoscience Data")
3. **Custom Selection**: Form-based harvester and parameter selection

**Form Integration**:
- Dynamic form generation based on available harvesters
- Harvester categorisation and grouping
- Operation type and parameter selection

## Data Flow Architecture

### 1. Admin Interface Workflow

```mermaid
graph TD
    A[User Selects Regions] --> B[Chooses Harvest Action]
    B --> C[HarvestActionMixin Processes]
    C --> D[Creates Celery Task]
    D --> E[harvest_region_task Executes]
    E --> F[Registry Gets Harvesters]
    F --> G[Regional Config Applied]
    G --> H[Harvesters Execute]
    H --> I[Results Aggregated]
    I --> J[RegionalHarvestLog Updated]
```

### 2. CLI Workflow

```mermaid
graph TD
    A[CLI Command] --> B[Registry Discovery]
    B --> C[Country Resolution]
    C --> D[Harvester Instantiation]
    D --> E[Direct Execution]
    E --> F[Results Processing]
    F --> G[Console Output]
```

### 3. Service Layer Integration

```mermaid
graph TD
    A[HarvestRequest Created] --> B[Validation & Resolution]
    B --> C[Execution Mode Detection]
    C --> D{Mode}
    D -->|Async| E[Celery Task]
    D -->|Sync| F[Direct Execution]
    D -->|Dry Run| G[Validation Only]
    E --> H[HarvestResult]
    F --> H
    G --> H
```

## Extension Points

### Adding New Harvesters

**Step 1**: Create harvester class
```python
# harvesters/new_source_harvester.py
from .base_harvester import BaseHarvester

class NewSourceHarvester(BaseHarvester):
    @property
    def source_name(self) -> str:
        return "New Data Source"
    
    @property
    def supported_regions(self) -> List[str]:
        return ['EU', 'NA']  # Specify supported regions
    
    @property
    def data_categories(self) -> List[str]:
        return ['environmental', 'climate']  # Specify categories
    
    def discover_datasets(self) -> List[Dict[str, Any]]:
        # Implementation specific to data source
        pass
    
    def harvest(self, max_results=1000, dry_run=False):
        # Implementation specific to data source
        pass
```

**Step 2**: Auto-discovery
- No configuration changes required
- Registry automatically finds new class
- Admin interface updates dynamically
- CLI gains new harvester option

### Adding New Regions

**Database Approach**:
```python
# Create via Django admin or programmatically
HarvestRegion.objects.create(
    code='NORDIC',
    name='Nordic Countries',
    region_type='custom',
    country_codes=['DNK', 'SWE', 'NOR', 'FIN', 'ISL'],
    is_active=True,
    enable_harvesting=True
)
```

**Model Extension**:
- Add new regional codes to `REGIONAL_CODES` choices
- Extend hierarchical relationships as needed
- Geographic boundaries via bbox or complex geometry

## Performance Considerations

### Scalability Features

1. **Background Processing**: Non-blocking admin interface
2. **Configurable Limits**: Results per harvester (1-10000)
3. **Regional Filtering**: Process only relevant geographic areas
4. **Incremental Harvesting**: Update-only operations
5. **Error Isolation**: Individual harvester failures don't stop others

### Resource Management

1. **Connection Pooling**: Shared HTTP sessions with retry logic
2. **Rate Limiting**: Harvester-specific request throttling
3. **Memory Efficiency**: Streaming data processing where possible
4. **Database Optimisation**: Bulk operations and indexed queries

### Monitoring and Observability

1. **Comprehensive Logging**: Operation timeline and debugging info
2. **Performance Metrics**: Duration, datasets processed, success rates
3. **Error Tracking**: Detailed error messages and context
4. **Task Monitoring**: Celery integration for queue visibility

## Security Considerations

### Data Source Authentication
- Harvester-specific authentication handling
- Credential management via Django settings
- OAuth and API key support

### Regional Access Control
- Region-level enable/disable controls
- Country-specific filtering validation
- Administrative approval workflows (future)

### Background Task Security
- Task parameter validation
- User context preservation
- Audit trail maintenance

## Future Extensions

### Planned Enhancements

1. **API Interface**: RESTful harvest endpoints
2. **Webhook Notifications**: Real-time harvest status updates  
3. **Advanced Scheduling**: Cron-like recurring harvest definitions
4. **Data Quality Metrics**: Source reliability scoring
5. **Federation Support**: Multi-instance harvest coordination

### Integration Points

1. **External APIs**: RESTful integration endpoints
2. **Message Queues**: Enhanced Celery workflow coordination
3. **Monitoring Systems**: Prometheus/Grafana metrics export
4. **Notification Services**: Email, Slack, webhook notifications

This architecture provides a solid foundation for scalable, maintainable, and extensible geospatial data harvesting while maintaining consistency across all user interfaces.