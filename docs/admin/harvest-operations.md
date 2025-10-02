# Django Admin Harvest Operations

This document describes how to use the Django admin interface to harvest geospatial data from multiple sources across different regions and countries.

## Overview

The Django admin harvest interface provides a user-friendly way to:
- Harvest data for specific regions or countries
- Use multiple data sources simultaneously 
- Monitor harvest progress and results
- Manage regional definitions and harvest history

All harvest operations run as background tasks, allowing you to continue using the admin interface while harvests execute.

## Quick Start

### Basic Harvest Workflow

1. **Navigate to Regional Harvesting**
   - Go to Django Admin → Datasets → Harvest Regions
   - Find or create the region you want to harvest

2. **Select Region(s)**
   - Tick the checkbox(es) next to your target region(s)
   - Only regions with "Is active" and "Enable harvesting" enabled will be processed

3. **Choose Harvest Action**
   - From the "Action" dropdown, select your preferred harvest type:
     - **🚀 Quick Harvest (All Sources)** - Uses all available data sources
     - **📊 Harvest [Category] Data** - Harvests specific data categories
     - **⚙️ Custom Harvester Selection** - Choose specific harvesters

4. **Execute and Monitor**
   - Click "Go" to start the harvest
   - Monitor progress in "Regional Harvest Logs"

## Available Actions

### Quick Harvest (All Sources)
**Use case**: General data collection using all available harvesters

- Automatically uses all discovered data sources
- Full harvest operation with default settings (1000 results per source)
- Fastest way to get comprehensive data coverage

**Example**: Harvesting all available data for European countries
```
1. Select regions: Western Europe, Eastern Europe
2. Action: 🚀 Quick Harvest (All Sources)
3. Click Go
```

### Category-Based Harvesting
**Use case**: Focused data collection for specific themes

Available categories include:
- **📊 Harvest Geoscience Data** - Geological surveys, earthquake data, elevation
- **📊 Harvest Government Data** - Official mapping agencies and authorities  
- **📊 Harvest Transport Data** - Road networks, rail, public transport
- **📊 Harvest Boundaries Data** - Administrative boundaries and jurisdictions

**Example**: Getting transport infrastructure for France
```
1. Select region containing France (e.g., Western Europe)
2. Action: 📊 Harvest Transport Data  
3. Click Go
```

### Custom Harvester Selection
**Use case**: Precise control over data sources and parameters

Provides form interface for:
- **Harvester Selection**: Checkbox for each available harvester
- **Operation Type**: Full Harvest, Incremental Harvest, or Metadata Refresh
- **Max Results**: Limit results per harvester (1-10000)

**Example**: Getting USGS data only for specific countries
```
1. Select target region(s)
2. Action: ⚙️ Custom Harvester Selection
3. In form:
   - Uncheck all harvesters except USGS
   - Set Operation Type: Full Harvest
   - Set Max Results: 2000
4. Click Go
```

## Regional Definitions

### Using Pre-defined Regions

The system includes UN M49 standard regions:

**Continental Regions**:
- Europe (EU), Asia (AS), Africa (AF)
- North America (NA), South America (SA)
- Oceania (OC), Antarctica (AN)

**Sub-regions**:
- Western Europe (WE), Eastern Europe (EE)
- Southern Asia (SA_AS), South-Eastern Asia (SEA)
- Northern Africa (NA_AF), Western Africa (WA_AF)
- And many more...

**Special Regions**:
- GLOBAL - Worldwide harvesting
- ARCTIC - Arctic region datasets
- CUSTOM - User-defined regions

### Creating Custom Regions

1. **Navigate to Harvest Regions**
   - Django Admin → Datasets → Harvest Regions → Add

2. **Configure Region**
   ```
   Code: CUSTOM_EU_NORDIC
   Name: Nordic Countries
   Region Type: Custom
   Country Codes: ["DNK", "SWE", "NOR", "FIN", "ISL"]
   Is Active: ✓
   Enable Harvesting: ✓
   ```

3. **Optional Geography**
   - Set bounding box coordinates
   - Upload complex geometry (MultiPolygon)

## Monitoring Harvest Operations

### Real-time Progress

After starting a harvest, you'll see a success message like:
```
Started All Sources harvest for 2 region(s) using 4 harvesters. 
Monitor progress in Regional Harvest Logs.
```

### Harvest Logs

Navigate to **Django Admin → Datasets → Regional Harvest Logs** to monitor:

**List View Shows**:
- Region name and harvester types used
- Operation status (Running, Completed, Failed)
- Datasets discovered, updated, failed counts
- Start time and duration
- Success/failure indicators

**Detail View Provides**:
- Complete operation timeline
- Detailed error messages (if any)
- Performance metrics
- Configuration used
- Celery task ID for advanced troubleshooting

### Status Indicators

| Status | Meaning |
|--------|---------|
| **Pending** | Task queued but not started |
| **Running** | Currently executing |
| **Completed** | Successful completion |
| **Failed** | Error occurred during harvest |
| **Cancelled** | Manually stopped |
| **Timeout** | Exceeded time limits |

## Data Source Information

### Currently Available Harvesters

The system auto-discovers available harvesters. Common ones include:

**USGS (United States Geological Survey)**
- **Regions**: Global coverage
- **Categories**: Geoscience, Earthquake, Elevation, Satellite, Geology, Natural Hazards
- **Data Types**: Scientific datasets, monitoring data, geological surveys

**Ordnance Survey (OS)**
- **Regions**: Great Britain (GBR)  
- **Categories**: Government, Mapping, Boundaries, Transport, Topographic
- **Data Types**: Official mapping products, administrative boundaries

**OpenStreetMap (OSM)**
- **Regions**: Global (focused on UK in current implementation)
- **Categories**: Crowdsourced, Transport, Boundaries, Infrastructure, Land Use
- **Data Types**: Community-mapped geographic features

**NASA Common Metadata Repository (CMR)**
- **Regions**: Global
- **Categories**: Satellite, Climate, Earth Science, NASA
- **Data Types**: Earth observation data, satellite imagery, climate datasets

### Adding New Data Sources

The system is designed for infinite extensibility. To add a new harvester:

1. **Create Harvester Class**
   - Extend `BaseHarvester`
   - Implement required methods
   - Define metadata properties

2. **Auto-Discovery**
   - Place in `harvesters/` directory
   - No configuration changes needed
   - Appears automatically in admin interface

## Advanced Usage

### Operational Parameters

**Operation Types**:
- **Full Harvest**: Complete dataset discovery and metadata extraction
- **Incremental Harvest**: Only new/changed datasets since last harvest  
- **Metadata Refresh**: Update existing dataset metadata only

**Result Limits**:
- Default: 1000 results per harvester
- Range: 1-10000 results
- Higher limits increase processing time

### Geographic Filtering

All harvesters respect regional filtering:
- Only datasets covering target countries are processed
- Geographic bounds checking applied automatically
- Country code validation using ISO 3166-1 alpha-3 standards

### Background Processing

- All harvests run as Celery background tasks
- Non-blocking interface - continue admin work during harvests
- Automatic retry on transient failures (max 3 attempts)
- Comprehensive error handling and logging

## Troubleshooting

### Common Issues

**"No active regions with harvesting enabled selected"**
- Ensure regions have both "Is active" and "Enable harvesting" checked
- Verify regions contain valid country codes

**"No harvesters selected" (Custom Selection)**
- At least one harvester must be checked in custom form
- Verify harvesters support the target region

**Harvest appears stuck in "Running" status**
- Automatic timeout after 4 hours marks as "Failed"
- Check system logs for detailed error information
- Verify Celery worker processes are running

**No datasets discovered despite successful completion**
- Check if target countries have available data from selected sources
- Review harvester-specific geographic coverage
- Consider adjusting result limits or operation type

### Getting Support

**Log Information**: 
- Regional Harvest Logs contain detailed error messages
- Task IDs provided for technical troubleshooting
- Performance metrics help identify bottlenecks

**System Status**:
- Use Django Admin to verify harvester registry
- Check Celery task queue status
- Review recent harvest success rates by source

## Best Practices

### Efficient Harvesting

1. **Start Small**: Test with single regions before large-scale operations
2. **Use Categories**: Focus on specific data types rather than harvesting everything
3. **Monitor Resources**: Large harvests can be resource-intensive
4. **Regular Maintenance**: Clean up old harvest logs periodically

### Regional Strategy

1. **Logical Grouping**: Use continental or sub-regional groupings
2. **Country Validation**: Ensure country codes are correct (ISO 3166-1 alpha-3)
3. **Active Management**: Disable regions not currently needed
4. **Custom Regions**: Create purpose-specific regional definitions

### Data Management

1. **Incremental Updates**: Use incremental harvests for regular updates
2. **Metadata Refresh**: Lightweight option for metadata-only updates  
3. **Result Limits**: Balance completeness with processing time
4. **Error Review**: Regularly check and resolve harvest errors

This documentation covers the complete Django admin harvest workflow. The system is designed to be intuitive while providing powerful options for advanced users.