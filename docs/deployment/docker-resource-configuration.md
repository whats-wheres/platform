# Docker Resource Configuration

This document outlines the optimal Docker resource allocation settings for the GIS Data Platform, particularly for high-performance systems and data import operations.

## Overview

The platform uses Docker Compose to manage multiple services. Resource limits are configured in the `docker-compose.yml` file to ensure optimal performance based on available system resources.

## Current Resource Allocations

### Database Container (db_platform)
- **Memory**: 12GB
- **CPUs**: 10 cores
- **Purpose**: PostgreSQL/PostGIS database with extensive spatial data

### API Container (api)  
- **Memory**: 10GB
- **CPUs**: 6 cores
- **Purpose**: Django application handling API requests and data processing

### Frontend Container (frontend)
- **Memory**: 1GB
- **CPUs**: 1 core
- **Purpose**: React development server

### Redis Container (redis)
- **Memory**: 256MB
- **CPUs**: 0.25 cores
- **Purpose**: Caching and session storage

### Nginx Container (nginx)
- **Memory**: 256MB
- **CPUs**: 0.25 cores
- **Purpose**: Reverse proxy and static file serving

## Performance Benchmarks

### Gazetteer Import Performance
Performance improvements achieved through resource optimization:

| Configuration | Memory (DB) | CPUs (DB) | Import Rate | Performance Gain |
|---------------|-------------|-----------|-------------|------------------|
| Original      | 1GB         | 0.5       | 685 rec/s   | Baseline         |
| Optimised     | 12GB        | 10        | 11,700 rec/s| 17x improvement  |

## System Requirements

### Recommended Hardware
- **CPU**: High-performance processor (tested on AMD Ryzen 9800X3D)
- **RAM**: Minimum 32GB system memory
- **Storage**: SSD recommended for database storage

### Configuration Guidelines

#### High-Performance Systems (32GB+ RAM, 8+ cores)
```yaml
services:
  db_platform:
    deploy:
      resources:
        limits:
          memory: 12G
          cpus: '10.0'
  
  api:
    deploy:
      resources:
        limits:
          memory: 10G
          cpus: '6.0'
```

#### Medium-Performance Systems (16GB+ RAM, 4+ cores)
```yaml
services:
  db_platform:
    deploy:
      resources:
        limits:
          memory: 6G
          cpus: '4.0'
  
  api:
    deploy:
      resources:
        limits:
          memory: 4G
          cpus: '2.0'
```

## Large Data Import Operations

### Batch Size Optimisation
For optimal performance during large data imports:
- **High-resource systems**: Use batch sizes of 10,000 records
- **Medium-resource systems**: Use batch sizes of 5,000 records
- **Low-resource systems**: Use batch sizes of 1,000-2,000 records

### Memory Considerations
- Database container should have sufficient memory for:
  - PostgreSQL shared buffers
  - Work memory for complex queries
  - Buffer cache for frequently accessed data
  
### CPU Allocation
- Database operations are CPU-intensive during imports
- Allocate majority of CPU resources to database container
- API container needs sufficient resources for Django processing

## Monitoring Resource Usage

### Docker Stats
Monitor container resource usage:
```bash
docker stats
```

### PostgreSQL Performance
Check database performance metrics:
```sql
-- Check buffer hit ratio (should be >99%)
SELECT 
  round(
    (sum(blks_hit) * 100.0) / (sum(blks_hit) + sum(blks_read)), 2
  ) AS buffer_hit_ratio
FROM pg_stat_database;

-- Check current connections
SELECT count(*) FROM pg_stat_activity;
```

## Troubleshooting

### Memory Issues
- **Symptoms**: Out of memory errors, container restarts
- **Solutions**: 
  - Increase memory limits
  - Reduce batch sizes
  - Enable swap if necessary

### CPU Bottlenecks
- **Symptoms**: High CPU usage, slow import speeds
- **Solutions**:
  - Increase CPU allocation
  - Reduce concurrent operations
  - Optimise database queries

### Disk I/O Issues
- **Symptoms**: High disk wait times, slow queries
- **Solutions**:
  - Use SSD storage
  - Increase shared_buffers
  - Optimise database indexes

## Configuration Files

### Primary Configuration
`docker-compose.yml` - Main production configuration

### Development Override
`docker-compose.dev.yml` - Development-specific overrides including:
- Port mappings for direct access
- Debug mode enablement
- Faster health check intervals

## Applying Changes

To apply new resource configurations:

1. Update `docker-compose.yml` with new resource limits
2. Restart containers to apply changes:
   ```bash
   cd gis_data_platform
   docker-compose -f docker-compose.yml -f docker-compose.dev.yml down
   docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
   ```

3. Monitor resource usage to verify changes took effect

## Best Practices

1. **Resource Planning**: Allocate resources based on actual system capacity
2. **Monitoring**: Regularly monitor container resource usage
3. **Testing**: Test performance after configuration changes
4. **Documentation**: Update this document when making changes
5. **Backup**: Always backup data before major configuration changes

## See Also

- [Deployment Guide](guide.md) - General deployment instructions
- [Pre-deployment Checklist](pre-deployment-checklist.md) - Deployment preparation
- [Security Checklist](security-checklist.md) - Security considerations