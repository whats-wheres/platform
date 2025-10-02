# Nominatim Self-Hosted Data Management Strategy

## Overview

This document outlines the comprehensive data management strategy for the self-hosted Nominatim geocoding service, covering data import, maintenance, backup, and optimisation strategies.

## Infrastructure Requirements

### Minimum Hardware Specifications
- **RAM**: 32GB (16GB database + 16GB system)
- **Storage**: 200GB SSD (50GB raw data + 100GB indices + 50GB flatnode)
- **CPU**: 8+ cores (for reasonable 6-hour import time)
- **Network**: Stable internet for initial data download (50GB+)

### Production Specifications
- **RAM**: 64GB+ (32GB database + 32GB system/cache)
- **Storage**: 500GB+ NVMe SSD for optimal performance
- **CPU**: 16+ cores (for 3-4 hour import time)
- **Network**: High-bandwidth connection for faster downloads

## Data Import Strategy

### 1. Import Style Selection

| Style | Size | Import Time | Coverage | Use Case |
|-------|------|-------------|----------|----------|
| `admin` | 10GB | 2-3h | Boundaries only | Lightweight/Testing |
| `street` | 25GB | 4-5h | Roads + boundaries | Navigation-focused |
| `address` | 40GB | 6-8h | Full addressing | **Recommended Production** |
| `full` | 50GB+ | 8-12h | All POIs | Maximum coverage |

**Default Configuration**: `address` style provides optimal balance of functionality and performance.

### 2. Regional vs Global Data

#### Global Planet Import
```bash
# Full planet data (default)
NOMINATIM_PBF_URL=https://planet.openstreetmap.org/pbf/planet-latest.osm.pbf
NOMINATIM_IMPORT_STYLE=address
NOMINATIM_THREADS=8
```

**Benefits**: Complete global coverage, no geographical limitations
**Drawbacks**: Large storage requirements, long import time

#### Regional Import Options
```bash
# UK only (recommended for UK-focused applications)
./scripts/nominatim-data-management.sh setup-regional europe/united-kingdom-latest.osm.pbf

# Europe
./scripts/nominatim-data-management.sh setup-regional europe-latest.osm.pbf

# North America
./scripts/nominatim-data-management.sh setup-regional north-america-latest.osm.pbf
```

**Benefits**: Faster import, smaller storage, better performance
**Drawbacks**: Limited geographical coverage

### 3. Initial Setup Process

#### Automated Setup
```bash
# Full automated setup with monitoring
./scripts/nominatim-data-management.sh full-setup
```

#### Manual Setup Steps
```bash
# 1. Check system requirements
./scripts/nominatim-data-management.sh check-space 200

# 2. Start container
cd gis_data_platform
docker-compose up -d nominatim

# 3. Monitor import progress
./scripts/nominatim-data-management.sh monitor-import

# 4. Verify health
./scripts/nominatim-data-management.sh health-check
```

## Data Update Strategy

### 1. Continuous Updates (Recommended for Production)
```bash
# Configuration
NOMINATIM_UPDATE_MODE=continuous
NOMINATIM_REPLICATION_URL=https://planet.openstreetmap.org/replication/minute/
```

**Features**:
- Automatic updates every minute
- Keeps data current with OSM changes
- Minimal performance impact

### 2. Scheduled Updates
```bash
# Configuration
NOMINATIM_UPDATE_MODE=once

# Cron job for daily updates
0 2 * * * /path/to/scripts/nominatim-data-management.sh update
```

### 3. Manual Updates
```bash
# On-demand data refresh
./scripts/nominatim-data-management.sh update
```

## Backup and Recovery Strategy

### 1. Automated Backup Schedule
```bash
# Daily backups (recommended)
0 1 * * * /path/to/scripts/nominatim-data-management.sh backup

# Weekly full system backup
0 0 * * 0 docker run --rm -v nominatim_db_data:/data -v $(pwd)/backups:/backup alpine tar czf /backup/nominatim_volumes_$(date +%Y%m%d).tar.gz /data
```

### 2. Backup Types

#### Database Dump Backup
```bash
# Create SQL dump backup
./scripts/nominatim-data-management.sh backup
```
- **Size**: 20-30GB compressed
- **Restore Time**: 2-4 hours
- **Use Case**: Regular automated backups

#### Volume Backup
```bash
# Create full volume backup
docker run --rm -v nominatim_db_data:/data -v $(pwd)/backups:/backup alpine tar czf /backup/nominatim_full_$(date +%Y%m%d).tar.gz /data
```
- **Size**: 40-60GB compressed
- **Restore Time**: 30-60 minutes
- **Use Case**: Complete system backups

### 3. Disaster Recovery

#### Recovery from SQL Backup
```bash
# Restore from SQL backup
./scripts/nominatim-data-management.sh restore /path/to/backup.sql.gz
```

#### Recovery from Volume Backup
```bash
# Stop services
docker-compose down

# Restore volume
docker run --rm -v nominatim_db_data:/data -v $(pwd)/backups:/backup alpine tar xzf /backup/nominatim_full_20241024.tar.gz -C /

# Restart services
docker-compose up -d
```

### 4. Backup Retention Policy
- **Daily backups**: Keep 7 days
- **Weekly backups**: Keep 4 weeks
- **Monthly backups**: Keep 12 months
- **Automated cleanup script**: Remove old backups to manage storage

## Performance Optimisation

### 1. PostgreSQL Tuning
```bash
# Production configuration
NOMINATIM_POSTGRES_SHARED_BUFFERS=8GB
NOMINATIM_POSTGRES_MAINTENANCE_WORK_MEM=16GB
NOMINATIM_POSTGRES_EFFECTIVE_CACHE_SIZE=32GB
```

### 2. Container Resource Allocation
```yaml
# Docker Compose resource limits
deploy:
  resources:
    limits:
      memory: 32G
      cpus: '16.0'
```

### 3. Storage Optimisation
- **Use NVMe SSDs**: 3-5x faster than SATA SSDs
- **Separate volumes**: Database and flatnode on different drives if possible
- **Regular maintenance**: Run VACUUM and ANALYZE on PostgreSQL

### 4. Query Performance
```bash
# Monitor query performance
docker exec nominatim-container psql -U nominatim -c "SELECT * FROM pg_stat_statements ORDER BY total_time DESC LIMIT 10;"
```

## Monitoring and Maintenance

### 1. Health Monitoring
```bash
# Automated health checks
*/5 * * * * /path/to/scripts/nominatim-data-management.sh health-check

# API response time monitoring
curl -w "%{time_total}" "http://localhost:8080/search?q=london&format=json&limit=1"
```

### 2. Storage Monitoring
```bash
# Check storage usage
./scripts/nominatim-data-management.sh storage

# Alert when storage > 80%
df -h | awk '$5 > 80 {print $0}' | mail -s "Storage Alert" admin@example.com
```

### 3. Performance Monitoring
```bash
# Database performance
docker exec nominatim-container psql -U nominatim -c "SELECT * FROM pg_stat_database WHERE datname='nominatim';"

# Container resource usage
docker stats nominatim-container --no-stream
```

### 4. Log Management
```yaml
# Configure log rotation in docker-compose.yml
logging:
  driver: "json-file"
  options:
    max-size: "100m"
    max-file: "5"
```

## Scaling Strategies

### 1. Vertical Scaling
- **Memory**: Add more RAM for better caching
- **CPU**: More cores for faster import/update processing
- **Storage**: Faster NVMe drives for better I/O

### 2. Horizontal Scaling
- **Read Replicas**: Multiple Nominatim containers for high availability
- **Load Balancing**: Nginx upstream configuration for multiple instances
- **Geographic Distribution**: Regional instances for global coverage

### 3. Caching Layers
- **Redis Caching**: Cache frequently requested geocoding results
- **CDN**: Cache static responses at edge locations
- **Application-level**: Cache in Django application layer

## Troubleshooting Common Issues

### 1. Import Failures
```bash
# Check container logs
docker logs nominatim-container --tail 100

# Check available space
df -h

# Restart import from checkpoint
docker exec nominatim-container nominatim import --continue import-from-file
```

### 2. Performance Issues
```bash
# Check database locks
docker exec nominatim-container psql -U nominatim -c "SELECT * FROM pg_locks WHERE NOT granted;"

# Analyze query performance
docker exec nominatim-container psql -U nominatim -c "EXPLAIN ANALYZE SELECT * FROM search_name WHERE name @@ 'london';"
```

### 3. Update Failures
```bash
# Check replication status
docker exec nominatim-container nominatim replication --status

# Reset replication
docker exec nominatim-container nominatim replication --init
```

## Security Considerations

### 1. Network Security
- **Internal Network**: Keep Nominatim on internal Docker network
- **API Access**: Restrict access via reverse proxy rules
- **Firewall**: Block direct access to port 8080 from external networks

### 2. Data Security
- **Backup Encryption**: Encrypt backups at rest
- **Access Controls**: Limit database access to necessary services only
- **Regular Updates**: Keep Nominatim container image updated

### 3. Compliance
- **Data Retention**: Follow data retention policies for geocoding logs
- **Privacy**: Ensure compliance with data protection regulations
- **Audit Logging**: Log all administrative actions

## Migration Path

### 1. From External OSM Nominatim
1. **Parallel Deployment**: Set up self-hosted alongside external service
2. **Gradual Migration**: Route percentage of traffic to self-hosted
3. **Performance Validation**: Compare response times and accuracy
4. **Complete Cutover**: Switch all traffic to self-hosted

### 2. Testing Strategy
```bash
# Compare results between services
curl "https://nominatim.openstreetmap.org/search?q=london&format=json&limit=1"
curl "http://localhost:8080/search?q=london&format=json&limit=1"
```

### 3. Rollback Plan
- **Keep external service**: Maintain external API as backup
- **Quick switchover**: Update NOMINATIM_BASE_URL environment variable
- **Health monitoring**: Automatic failover on health check failures

## Cost Analysis

### 1. Infrastructure Costs
- **Hardware**: $2000-5000 for production-grade server
- **Storage**: $200-500 for high-performance SSDs
- **Network**: Bandwidth costs for initial data download

### 2. Operational Costs
- **Maintenance**: 2-4 hours/week for monitoring and updates
- **Power/Hosting**: $100-300/month depending on hosting provider
- **Support**: Reduced dependency on external services

### 3. Cost Savings
- **API Costs**: Eliminate per-request charges
- **Rate Limits**: No restrictions on request volume
- **Reliability**: Reduced risk from external service outages

## Implementation Timeline

### Phase 1: Setup and Testing (Week 1-2)
- [ ] Hardware provisioning
- [ ] Initial container deployment
- [ ] Regional data import for testing
- [ ] Basic health monitoring setup

### Phase 2: Production Deployment (Week 3-4)
- [ ] Global data import
- [ ] Backup strategy implementation
- [ ] Performance optimisation
- [ ] Monitoring and alerting setup

### Phase 3: Migration and Optimisation (Week 5-6)
- [ ] Parallel deployment testing
- [ ] Performance comparison with external service
- [ ] Gradual traffic migration
- [ ] Complete cutover and external service decommission

---

**Status**: ✅ **IMPLEMENTATION READY**
**Next Steps**: Execute Phase 1 deployment with regional data testing

*Last Updated: 2024-09-24*
*Implementation Files: `docker-compose.yml`, `nominatim-data-management.sh`*