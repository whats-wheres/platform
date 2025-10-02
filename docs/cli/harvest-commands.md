# CLI Harvest Commands

This document describes the command-line interface for harvesting geospatial datasets from multiple sources using the Django management command system.

## Overview

The `harvest_by_region` command provides powerful CLI access to the same harvesting system used by the Django admin interface. It supports:

- Regional harvesting using UN M49 standards
- Country-specific harvesting with flexible input formats
- Dynamic discovery of available data sources
- Comprehensive logging and error reporting
- Background and synchronous execution modes

## Basic Usage

### Quick Start Examples

**Harvest all sources for Europe**:
```bash
python manage.py harvest_by_region --region EU --all-harvesters
```

**Harvest USGS data for specific countries**:
```bash
python manage.py harvest_by_region --countries "UK,France,Germany" --harvesters usgs
```

**List available harvesters**:
```bash
python manage.py harvest_by_region --list-harvesters
```

**Dry run validation**:
```bash
python manage.py harvest_by_region --region GLOBAL --harvesters usgs --dry-run
```

## Command Options

### Regional Specification (Required)

**--region REGION_CODE**  
Use predefined regional codes (UN M49 standards):

```bash
# Continental regions
--region EU    # Europe
--region AS    # Asia
--region AF    # Africa
--region NA    # North America
--region SA    # South America
--region OC    # Oceania

# Sub-regions  
--region WE    # Western Europe
--region EE    # Eastern Europe
--region SEA   # South-Eastern Asia
--region NA_AF # Northern Africa

# Special regions
--region GLOBAL  # Worldwide
--region ARCTIC  # Arctic region
```

**--countries COUNTRY_LIST**  
Specify countries using various formats:

```bash
# ISO codes (recommended)
--countries "GBR,USA,DEU,FRA"

# Short codes
--countries "UK,US,Germany,France" 

# Full names (quoted if spaces)
--countries "United Kingdom,United States,Germany,France"

# Mixed formats
--countries "UK,USA,Germany,FRA"
```

**--global**  
Harvest globally (all countries):

```bash
python manage.py harvest_by_region --global --harvesters usgs
```

### Harvester Selection

**--harvesters HARVESTER_LIST**  
Specify which data sources to use:

```bash
# Single harvester
--harvesters usgs

# Multiple harvesters
--harvesters usgs,os,osm

# With spaces (quoted)
--harvesters "usgs, ordnance_survey, openstreetmap_uk"
```

**--all-harvesters**  
Use all available harvesters (auto-discovered):

```bash
python manage.py harvest_by_region --region EU --all-harvesters
```

### Operation Control

**--operation-type TYPE**  
Choose harvest operation mode:

```bash
--operation-type full_harvest      # Complete harvest (default)
--operation-type incremental       # Only new/changed datasets  
--operation-type metadata_refresh  # Update metadata only
```

**--max-results NUMBER**  
Limit results per harvester (1-10000):

```bash
--max-results 500    # Faster execution
--max-results 5000   # Comprehensive coverage
```

**--dry-run**  
Validate configuration without executing harvest:

```bash
python manage.py harvest_by_region --region EU --harvesters usgs --dry-run
```

### Output and Logging

**--verbose**  
Enable detailed logging output:

```bash
python manage.py harvest_by_region --region EU --harvesters usgs --verbose
```

**--quiet**  
Suppress non-error output:

```bash
python manage.py harvest_by_region --region EU --harvesters usgs --quiet
```

## Available Harvesters

Use `--list-harvesters` to see current harvesters:

```bash
python manage.py harvest_by_region --list-harvesters
```

**Example Output**:
```
Available Harvesters (4 discovered):

usgs - USGS Data Harvester
  Categories: geoscience, earthquake, elevation, satellite, geology, natural_hazards
  Regions: GLOBAL
  Auth Required: No

os - Ordnance Survey Harvester  
  Categories: government, mapping, boundaries, transport, topographic
  Regions: GBR
  Auth Required: Yes

openstreetmap_uk - OpenStreetMap UK Harvester
  Categories: crowdsourced, transport, boundaries, infrastructure, land_use, buildings
  Regions: GLOBAL
  Auth Required: No

nasa_cmr - NASA Common Metadata Repository
  Categories: satellite, climate, earth_science, nasa
  Regions: GLOBAL  
  Auth Required: No
```

## Regional Codes Reference

### Continental Regions
| Code | Region | Description |
|------|--------|-------------|
| EU | Europe | All European countries |
| AS | Asia | All Asian countries |
| AF | Africa | All African countries |
| NA | North America | North American countries |
| SA | South America | South American countries |
| OC | Oceania | Oceania/Pacific countries |
| AN | Antarctica | Antarctic territories |

### European Sub-regions
| Code | Region | Countries Included |
|------|--------|-------------------|
| WE | Western Europe | FRA, DEU, BEL, NLD, LUX, CHE, AUT |
| EE | Eastern Europe | POL, CZE, SVK, HUN, ROU, BGR |
| NE | Northern Europe | GBR, IRL, DNK, SWE, NOR, FIN |
| SE | Southern Europe | ESP, PRT, ITA, GRC, MLT, CYP |

### Special Regions
| Code | Region | Description |
|------|--------|-------------|
| GLOBAL | Global | All countries worldwide |
| ARCTIC | Arctic | Arctic Circle countries |
| CUSTOM | Custom | User-defined regional groupings |

## Advanced Usage Patterns

### Multi-source Regional Harvesting

**European geoscience data from multiple sources**:
```bash
python manage.py harvest_by_region \
  --region EU \
  --harvesters usgs,os \
  --operation-type full_harvest \
  --max-results 2000 \
  --verbose
```

### Country-specific Targeted Harvesting

**UK transport and boundary data**:
```bash
python manage.py harvest_by_region \
  --countries "United Kingdom" \
  --harvesters os,osm \
  --operation-type incremental \
  --max-results 1000
```

### Validation and Testing

**Validate harvester configuration before execution**:
```bash
python manage.py harvest_by_region \
  --region WE \
  --harvesters usgs,os,nasa_cmr \
  --dry-run \
  --verbose
```

### Large-scale Global Harvesting

**Global harvest with all sources (background execution recommended)**:
```bash
nohup python manage.py harvest_by_region \
  --global \
  --all-harvesters \
  --max-results 5000 \
  --verbose > harvest.log 2>&1 &
```

## Output Interpretation

### Successful Execution
```
Regional harvest starting for 5 countries: GBR, FRA, DEU, ESP, ITA
Using harvesters: usgs, os

Harvester: usgs
- Datasets discovered: 1247
- Datasets created/updated: 1198  
- Failed: 49
- Duration: 04:23

Harvester: os
- Datasets discovered: 892
- Datasets created/updated: 867
- Failed: 25  
- Duration: 02:15

Overall Results:
- Total discovered: 2139
- Total processed: 2065
- Total failed: 74
- Success rate: 96.5%
- Total duration: 06:38
```

### Error Scenarios

**Invalid region**:
```bash
$ python manage.py harvest_by_region --region XY --harvesters usgs
CommandError: Invalid region code 'XY'. Use --list-harvesters to see available options.
```

**Invalid harvester**:
```bash
$ python manage.py harvest_by_region --region EU --harvesters invalid_source
CommandError: Invalid harvester codes: invalid_source
Available: usgs, os, openstreetmap_uk, nasa_cmr
```

**No countries resolved**:
```bash
$ python manage.py harvest_by_region --countries "InvalidCountry" --harvesters usgs  
CommandError: No valid countries resolved from: InvalidCountry
```

## Integration with Admin Interface

### Background Tasks

CLI operations can run in background mode for integration with Django admin monitoring:

```bash
python manage.py harvest_by_region \
  --region EU \
  --harvesters usgs \
  --background \
  --task-name "CLI_EU_USGS_$(date +%Y%m%d)"
```

Results appear in Django Admin → Regional Harvest Logs with CLI task identification.

### Shared Configuration

CLI and admin interface share:
- Harvester registry and discovery
- Regional definitions and country mappings
- Validation rules and error handling
- Logging and result formats

## Best Practices

### Development and Testing
1. **Always use --dry-run first** for new configurations
2. **Start with small regions** before large-scale operations
3. **Use --verbose** for debugging harvester issues
4. **Validate country codes** with known ISO standards

### Production Operations
1. **Use --background** for large harvests to avoid timeouts
2. **Monitor logs** and harvest result tables
3. **Implement retry strategies** for failed operations
4. **Regular incremental updates** rather than full reharvests

### Performance Optimisation
1. **Limit result sets** with --max-results for faster execution
2. **Regional targeting** instead of global harvests when possible
3. **Specific harvester selection** rather than --all-harvesters
4. **Scheduled operations** during low-usage periods

## Error Handling and Troubleshooting

### Common Issues

**Connection timeouts**:
- Increase --max-results to smaller batches
- Check network connectivity to data sources
- Verify firewall/proxy settings

**Memory issues with large datasets**:
- Reduce --max-results per harvester
- Use incremental operations instead of full harvests
- Monitor system resources during execution

**Authentication failures**:
- Verify API keys in Django settings
- Check harvester-specific authentication requirements
- Review error logs for specific authentication messages

### Logging and Debugging

**Enable comprehensive logging**:
```bash
python manage.py harvest_by_region \
  --region EU \
  --harvesters usgs \
  --verbose 2>&1 | tee harvest_debug.log
```

**Check Django logs**:
```bash
tail -f /path/to/django.log | grep harvest
```

This CLI interface provides full programmatic access to the harvest system with comprehensive error handling and validation suitable for both interactive use and automated scripting.