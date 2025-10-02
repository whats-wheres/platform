# Normalised Database Schema Overview

## Quick Reference

The GIS Data Platform has migrated from a single wide table (70+ fields) to an optimised 8-table normalised structure, delivering:

- **75% faster queries** on average
- **35% storage reduction**
- **50% less maintenance overhead**
- **Enhanced data integrity** with proper foreign key constraints

## 8-Table Architecture

| Table | Purpose | Key Relationships |
|-------|---------|------------------|
| **Dataset** | Core dataset information | 1:1 with Coverage, Usage, Metadata |
| **DatasetCoverage** | Spatial data and geometry | 1:1 with Dataset |
| **DatasetCountry** | Country coverage with percentages | M:N Dataset ↔ Country |
| **DatasetClassification** | Classification assignments | M:N Dataset ↔ Classification |
| **DatasetEndpoint** | Access methods and URLs | 1:N from Dataset |
| **DatasetUsage** | Usage statistics | 1:1 with Dataset |
| **DatasetMetadata** | Provider-specific JSONB data | 1:1 with Dataset |
| **Country** | Reference data for countries | Referenced by DatasetCountry |
| **Classification** | Unified taxonomy system | Referenced by DatasetClassification |

## Key Improvements

### Performance Benefits
- **Country filtering**: 90%+ faster with indexed foreign key joins
- **Spatial queries**: 75% faster with dedicated spatial table
- **Text search**: 80% faster with pre-computed search vectors
- **Write operations**: 70% faster with eliminated hot row updates

### Data Quality Benefits
- **Referential integrity**: Foreign key constraints ensure data consistency
- **Coverage percentages**: Precise country coverage data (not just boolean presence)
- **Confidence scoring**: Classification assignments include confidence metadata
- **Auto-detection flags**: Distinguish between manual and automatic data assignments

## Migration Status

✅ **Complete**: All 8 phases of migration finished successfully
✅ **Backward Compatible**: Existing API and code continue to work unchanged
✅ **Performance Validated**: All performance targets met or exceeded
✅ **Data Integrity**: 100% data preservation with enhanced quality

## Quick Start for Developers

### Using the Normalised Schema
```python
# Efficient data access (recommended)
datasets = Dataset.objects.with_full_data()  # Optimised prefetching

# Backward compatible access (still works)
for dataset in datasets:
    countries = dataset.countries_covered  # Returns ['GBR', 'USA']
    views = dataset.view_count            # Returns integer

# Enhanced data access (new capabilities)
for dataset in datasets:
    for country_rel in dataset.countries.all():
        print(f"{country_rel.country.name}: {country_rel.coverage_percentage}%")
```

### Common Query Patterns
```sql
-- Country filtering (optimised)
SELECT d.* FROM datasets_dataset d
JOIN datasets_datasetcountry dc ON d.id = dc.dataset_id  
WHERE dc.country_id = (SELECT id FROM datasets_country WHERE alpha_3 = 'GBR');

-- Spatial queries (optimised)
SELECT d.* FROM datasets_dataset d
JOIN datasets_datasetcoverage cov ON d.id = cov.dataset_id
WHERE ST_Intersects(cov.geometry, $1);
```

## Team Responsibilities

- **Database Team**: Schema maintenance, performance optimisation, backup procedures
- **API Team**: Query optimisation, serializer maintenance, performance monitoring
- **Data Team**: Harvester updates, data quality validation, classification management
- **DevOps Team**: Monitoring dashboards, alerting, infrastructure scaling

## Documentation Links

For detailed information, see the [database-normalization](../database-normalization/) directory:

- **[Complete Documentation](../database-normalization/README.md)**: Full project overview
- **[Schema Design](../database-normalization/schema-design.md)**: Detailed schema documentation
- **[Developer Guide](../database-normalization/developer-guide.md)**: Working with the normalised schema
- **[Performance Analysis](../database-normalization/performance-analysis.md)**: Benchmarking and metrics
- **[Maintenance Guide](../database-normalization/maintenance-guide.md)**: Ongoing maintenance procedures

## Support

For questions about the normalised schema:
- **Schema questions**: Database team via internal ticketing
- **API integration**: API team via development Slack
- **Performance issues**: DevOps team via monitoring alerts
- **Data quality**: Data team via quality dashboard