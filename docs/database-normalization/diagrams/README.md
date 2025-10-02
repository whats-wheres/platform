# Database Normalisation Diagrams

This directory contains visual documentation for the database normalisation project.

## Entity Relationship Diagrams

### erd-normalised-schema.png
- Complete ERD showing all 8 tables and their relationships
- Foreign key constraints and cardinalities
- Primary and unique key constraints

### erd-legacy-vs-normalised.png
- Side-by-side comparison of legacy wide table vs normalised schema
- Migration mapping between old and new structures

## Data Flow Diagrams

### migration-flow.png
- 8-phase migration process workflow
- Data transformation and validation steps
- Rollback decision points

### harvester-flow.png
- Updated harvester data flow for normalised schema
- Component mapping from raw data to normalised tables

## Performance Comparison Charts

### query-performance-comparison.png
- Before/after performance benchmarks
- Response time improvements by operation type
- Query complexity vs execution time analysis

### storage-efficiency.png
- Storage utilisation comparison
- Index overhead analysis
- Maintenance operation performance

## Architecture Diagrams

### application-architecture.png
- Updated application layer architecture
- API endpoint structure for normalised data access
- Caching and optimisation strategies

## Diagram Sources

Diagrams are created using:
- **ERDs**: pgModeler, ERDPlus, or Lucidchart
- **Flow Diagrams**: Draw.io, Lucidchart, or Visio
- **Performance Charts**: Generated from monitoring data using Python/matplotlib or similar tools

## Updating Diagrams

When modifying the database schema:

1. Update the ERD to reflect structural changes
2. Regenerate performance comparison charts if significant changes are made
3. Update data flow diagrams if harvester or API logic changes
4. Ensure all diagrams are exported in both PNG (for documentation) and source formats

## File Naming Convention

- `erd-*.png` - Entity Relationship Diagrams
- `flow-*.png` - Process Flow Diagrams  
- `perf-*.png` - Performance Analysis Charts
- `arch-*.png` - Architecture Diagrams

All diagram source files should be stored with appropriate extensions (.pgmodeler, .drawio, .vsdx, etc.).