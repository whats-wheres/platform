# Django Migration Governance & Best Practices

## Overview

This document establishes the mandatory procedures for managing Django database migrations in the GIS Data Platform. All team members **MUST** follow these procedures to ensure database consistency and deployment safety.

---

## CRITICAL RULES - NEVER BREAK THESE

### **NEVER DO**
1. **NEVER edit applied migrations** - Creates inconsistencies across environments
2. **NEVER delete migration files** once committed to main branch
3. **NEVER skip migrations** during deployment
4. **NEVER run migrations manually** on production without backup
5. **NEVER commit migrations** without testing in development first
6. **NEVER use auto-generated names** for important migrations

### **ALWAYS DO**
1. **ALWAYS use descriptive names** for new migrations
2. **ALWAYS test migrations** in development environment first
3. **ALWAYS backup database** before production migrations
4. **ALWAYS document breaking changes** in migration docstrings
5. **ALWAYS validate migrations** before deployment using provided scripts

---

## Migration Naming Convention

### **Required Format**
```bash
# Use descriptive names instead of auto-generated ones
python manage.py makemigrations --name add_premium_features datasets
python manage.py makemigrations --name optimize_search_indexes datasets  
python manage.py makemigrations --name fix_data_consistency_issue datasets
```

### **Naming Patterns**
- **New Features**: `add_feature_name` (e.g., `add_os_downloads_api`)
- **Performance**: `optimize_component_name` (e.g., `optimize_spatial_queries`)
- **Bug Fixes**: `fix_issue_description` (e.g., `fix_null_constraint_error`)
- **Data Changes**: `update_data_description` (e.g., `update_british_spellings`)
- **Schema Changes**: `alter_model_description` (e.g., `alter_dataset_indexes`)

---

## Migration Documentation Template

### **Required Docstring Format**
```python
class Migration(migrations.Migration):
    """
    Brief Description of What This Migration Does
    
    Detailed explanation of:
    - What changes are being made
    - Why these changes are necessary  
    - Any data transformation logic
    - Dependencies or prerequisites
    
    Safe for production: Yes/No
    Reversible: Yes/No (explain any limitations)
    Data loss risk: None/Low/Medium/High (explain what data might be lost)
    Performance impact: None/Low/Medium/High (explain any long-running operations)
    
    Dependencies: list any special requirements
    Special instructions: any manual steps required
    """
```

### **Example Documentation**
```python
class Migration(migrations.Migration):
    """
    Add OS Downloads API Integration Models
    
    Creates models to support Ordnance Survey Downloads API integration:
    - OSDataPackage: Tracks OS data products (OpenData vs Premium)
    - OSDataPackageVersion: Manages versioned releases  
    - OSDownloadRequest: Logs user download requests
    
    This migration enables the new OS Downloads feature allowing users
    to download official OS data directly through the platform.
    
    Safe for production: Yes (additive changes only)
    Reversible: Yes (no data dependencies)
    Data loss risk: None
    Performance impact: Low (simple table creation)
    
    Dependencies: Requires datasets app v0.11+
    Special instructions: None required
    """
```

---

## Migration Development Workflow

### **1. Development Phase**
```bash
# Create feature branch
git checkout -b feature/new-migration-name

# Create migration with descriptive name
python manage.py makemigrations --name add_feature_name app_name

# Add comprehensive docstring to migration file
# Test migration locally
python manage.py migrate

# Test reverse migration
python manage.py migrate app_name previous_migration_number

# Re-apply migration  
python manage.py migrate
```

### **2. Testing Phase**
```bash
# Run migration validation
./scripts/validate_migrations_docker.sh --verbose

# Test on fresh database
docker-compose down -v
docker-compose up -d db
docker-compose exec api python manage.py migrate

# Test with production-like data volume
# Run performance tests if migration affects large tables
```

### **3. Review Phase**
```bash
# Create pull request with:
# - Migration file with proper docstring
# - Test results
# - Performance impact assessment
# - Rollback plan (if needed)

# Peer review checklist:
# - Descriptive migration name
# - Comprehensive docstring  
# - Tested locally
# - No breaking changes
# - Backwards compatible (if required)
```

### **4. Deployment Phase**
```bash
# Pre-deployment validation
python scripts/pre_deployment_migration_check.py --environment staging

# Staging deployment
# Test all functionality after migration

# Production deployment (with backup!)
# 1. Create database backup
# 2. Run pre-deployment check
# 3. Apply migrations during maintenance window
# 4. Verify application functionality
# 5. Monitor for issues
```

---

## Tools & Scripts

### **Migration Validation**
```bash
# Docker-based validation (preferred)
./scripts/validate_migrations_docker.sh --verbose

# Pre-deployment safety check
python scripts/pre_deployment_migration_check.py --environment prod
```

### **Migration Health Check**
```bash
# Check migration status
docker-compose exec api python manage.py showmigrations

# Validate migration plan
docker-compose exec api python manage.py showmigrations --plan

# Check for issues
docker-compose exec api python manage.py check
```

---

## Deployment Procedures

### **Staging Deployment**
1. Run migration validation scripts
2. Deploy to staging environment
3. Apply migrations: `docker-compose exec api python manage.py migrate`
4. Test all affected functionality
5. Monitor for issues

### **Production Deployment**
1. **MANDATORY**: Create database backup
2. Run pre-deployment safety check
3. Schedule maintenance window
4. Deploy application code
5. Apply migrations: `docker-compose exec api python manage.py migrate`
6. Verify application health
7. Monitor for issues
8. Document any issues or rollback procedures used

### **Emergency Rollback**
```bash
# If migration causes issues, rollback to previous migration
docker-compose exec api python manage.py migrate app_name previous_migration_number

# Restore from backup if data corruption occurred
# Follow database restore procedures
```

---

## Migration Monitoring

### **Key Metrics to Monitor**
- Migration execution time
- Database size before/after migration
- Application response time post-migration
- Error rates in logs
- User-reported issues

### **Post-Migration Checklist**
- [ ] All services started successfully
- [ ] Database queries performing within expected parameters
- [ ] No increase in error rates
- [ ] Critical user journeys working
- [ ] Monitoring dashboards showing normal metrics

---

## Special Cases

### **Large Data Migrations**
- **Plan for downtime**: Migrations affecting >100k records may require maintenance window
- **Use batch processing**: Implement `batch_size` for large data updates
- **Monitor memory usage**: Large migrations can consume significant resources
- **Test with production data**: Use anonymized production dataset for testing

### **Breaking Changes**
- **Require approval**: All breaking changes need senior developer approval
- **Document rollback**: Provide detailed rollback instructions
- **Coordinate deployment**: Breaking changes require coordinated deployment across all environments

### **Data Loss Risk**
- **Double confirmation**: Migrations with data loss risk require two approvals
- **Backup verification**: Verify backup can be restored before proceeding
- **User communication**: Notify users of any potential data impact

---

## Troubleshooting

### **Common Issues**

#### "Migration already exists"
```bash
# Check for migration conflicts
git status
git log --oneline --graph migrations/

# Resolve by merging or renaming conflicting migrations
```

#### "Relation already exists"
```bash
# Fake the migration if relation already exists in database
docker-compose exec api python manage.py migrate --fake app_name migration_number
```

#### "Migration dependencies"
```bash
# Check migration order
docker-compose exec api python manage.py showmigrations --plan

# Fix dependency chain if needed
```

### **Emergency Contacts**
- **Database Issues**: Senior Backend Developer
- **Deployment Issues**: DevOps Team
- **Data Loss**: Project Lead + Database Administrator

---

## Learning Resources

### **Django Documentation**
- [Django Migrations](https://docs.djangoproject.com/en/stable/topics/migrations/)
- [Migration Operations](https://docs.djangoproject.com/en/stable/ref/migration-operations/)

### **Team Resources**
- Migration validation scripts: `./scripts/`
- Example migrations: `api/datasets/migrations/0012_*` (documented examples)
- Team wiki: Internal migration troubleshooting guide

---

## Compliance Checklist

Before any migration reaches production, verify:

- [ ] **Descriptive Name**: Migration has meaningful, descriptive name
- [ ] **Documentation**: Comprehensive docstring with all required sections
- [ ] **Testing**: Tested in development environment
- [ ] **Validation**: Passed all validation scripts
- [ ] **Review**: Code reviewed by senior developer
- [ ] **Backup**: Production backup verified (for production deployments)
- [ ] **Rollback Plan**: Documented rollback procedure (for risky migrations)
- [ ] **Performance**: Performance impact assessed and acceptable
- [ ] **Dependencies**: All dependencies documented and available

---

## Success Metrics

**Our migration process is successful when:**
- Zero production downtime from migration issues
- 100% of migrations have descriptive names and documentation
- All migrations pass validation before deployment
- Database consistency maintained across all environments
- Team members follow established procedures

**Review this document monthly and update based on lessons learned.**

---

*Last Updated: August 2025*  
*Document Version: 1.0*  
*Mandatory Compliance: All Team Members*