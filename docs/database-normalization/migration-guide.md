# Database Migration Guide

## Migration Overview

This guide documents the complete 8-phase migration process that transforms the legacy wide-table database structure into a properly normalised 8-table architecture. The migration is designed as a zero-downtime operation with comprehensive validation and rollback procedures.

### Migration Timeline

| Phase | Duration | Dependencies | Validation Steps |
|-------|----------|--------------|------------------|
| **Phase 1**: Schema Creation | 2 weeks | None | Schema validation, constraint testing |
| **Phase 2**: Data Migration | 3 weeks | Phase 1 | Data integrity validation, performance testing |
| **Phase 3**: GlobalGazetteer Integration | 2 weeks | Phase 2 | Spatial validation, country detection accuracy |
| **Phase 4**: Model Updates | 2 weeks | Phase 3 | API compatibility, unit test validation |
| **Phase 5**: API Updates | 3 weeks | Phase 4 | Integration testing, performance validation |
| **Phase 6**: Harvester Updates | 2 weeks | Phase 5 | Harvester functionality, data flow validation |
| **Phase 7**: Search Updates | 2 weeks | Phase 6 | Search accuracy, performance validation |
| **Phase 8**: Cleanup | 1 week | Phase 7 | Final validation, performance optimisation |

**Total Migration Duration**: 17 weeks

## Phase 1: Schema Creation

### Overview
Creation of the complete normalised database schema including all tables, indexes, constraints, and supporting infrastructure.

### Pre-Migration Checklist
- [ ] Database backup completed
- [ ] Schema design review completed
- [ ] Migration scripts reviewed and tested
- [ ] Rollback procedures documented and tested
- [ ] Monitoring alerts configured

### Migration Steps

#### 1.1 Create Core Tables
```bash
# Execute schema creation scripts
python manage.py migrate datasets 0001_create_normalized_schema

# Validate table creation
python manage.py shell -c "
from django.db import connection
cursor = connection.cursor()
cursor.execute(\"SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE 'datasets_%'\")
print('Created tables:', [row[0] for row in cursor.fetchall()])
"
```

#### 1.2 Create Indexes
```sql
-- Performance indexes
CREATE INDEX CONCURRENTLY idx_dataset_provider_active ON datasets_dataset (provider, is_active) WHERE is_active = TRUE;
CREATE INDEX CONCURRENTLY idx_coverage_geometry ON datasets_datasetcoverage USING GIST (geometry);
CREATE INDEX CONCURRENTLY idx_dataset_search_vector ON datasets_dataset USING GIN (search_vector);

-- Monitor index creation progress
SELECT 
    schemaname, tablename, indexname, 
    pg_size_pretty(pg_relation_size(indexrelid)) as size
FROM pg_stat_user_indexes 
WHERE schemaname = 'public' AND tablename LIKE 'datasets_%'
ORDER BY pg_relation_size(indexrelid) DESC;
```

#### 1.3 Create Functions and Triggers
```sql
-- Search vector maintenance trigger
CREATE OR REPLACE FUNCTION update_dataset_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector := to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.description, ''));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_search_vector
    BEFORE INSERT OR UPDATE ON datasets_dataset
    FOR EACH ROW
    EXECUTE FUNCTION update_dataset_search_vector();
```

### Validation Procedures

#### 1.1 Schema Validation
```sql
-- Verify all tables created
SELECT table_name, table_type 
FROM information_schema.tables 
WHERE table_schema = 'public' AND table_name LIKE 'datasets_%'
ORDER BY table_name;

-- Verify constraints
SELECT con.conname, con.contype, rel.relname
FROM pg_constraint con
JOIN pg_class rel ON rel.oid = con.conrelid
WHERE rel.relname LIKE 'datasets_%'
ORDER BY rel.relname, con.conname;
```

#### 1.2 Performance Baseline
```sql
-- Establish performance baseline
EXPLAIN (ANALYZE, BUFFERS) 
SELECT count(*) FROM datasets_dataset_old WHERE is_active = TRUE;

-- Record baseline metrics
INSERT INTO migration_metrics (phase, metric_name, metric_value, recorded_at)
VALUES ('phase_1', 'baseline_active_datasets', (SELECT count(*) FROM datasets_dataset_old WHERE is_active = TRUE), CURRENT_TIMESTAMP);
```

### Rollback Procedures

#### 1.1 Emergency Rollback
```sql
-- Drop created objects in reverse order
DROP TRIGGER IF EXISTS trigger_update_search_vector ON datasets_dataset;
DROP FUNCTION IF EXISTS update_dataset_search_vector();
DROP TABLE IF EXISTS datasets_datasetclassification CASCADE;
DROP TABLE IF EXISTS datasets_datasetcountry CASCADE;
-- Continue for all tables...

-- Validate rollback
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' AND table_name LIKE 'datasets_%_new';
```

## Phase 2: Data Migration

### Overview
Transform and migrate data from the legacy wide table to the normalised structure, maintaining referential integrity and data quality.

### Migration Process

#### 2.1 Dataset Core Data
```python
# Execute via management command
python manage.py run_complete_migration --phase=2 --step=dataset_core

# Management command implementation
def migrate_dataset_core():
    """Migrate core dataset information"""
    batch_size = 1000
    total_datasets = Dataset_Old.objects.count()
    
    for i in range(0, total_datasets, batch_size):
        old_datasets = Dataset_Old.objects.all()[i:i+batch_size]
        new_datasets = []
        
        for old_ds in old_datasets:
            # Create new dataset record
            new_dataset = Dataset(
                id=old_ds.id,
                title=old_ds.title,
                description=old_ds.description,
                provider=old_ds.provider,
                source_id=old_ds.source_id,
                created_at=old_ds.created_at,
                updated_at=old_ds.updated_at,
                is_active=old_ds.is_active
            )
            new_datasets.append(new_dataset)
        
        # Batch insert
        Dataset.objects.bulk_create(new_datasets, batch_size=batch_size)
        
        print(f"Migrated {min(i + batch_size, total_datasets)}/{total_datasets} datasets")
```

#### 2.2 Spatial Data Migration
```python
def migrate_spatial_data():
    """Migrate spatial coverage information"""
    spatial_data = []
    
    for old_ds in Dataset_Old.objects.exclude(geometry__isnull=True):
        coverage = DatasetCoverage(
            dataset_id=old_ds.id,
            geometry=old_ds.geometry,
            bbox=old_ds.bbox,
            area_km2=old_ds.area_km2,
            centroid=old_ds.centroid,
            spatial_precision=old_ds.spatial_precision
        )
        spatial_data.append(coverage)
        
        if len(spatial_data) >= 500:
            DatasetCoverage.objects.bulk_create(spatial_data)
            spatial_data = []
    
    # Insert remaining records
    if spatial_data:
        DatasetCoverage.objects.bulk_create(spatial_data)
```

#### 2.3 Country Relationships
```python
def migrate_country_relationships():
    """Convert ArrayField country codes to M:N relationships"""
    country_relationships = []
    
    # Get country mapping
    country_mapping = {c.alpha_3: c.id for c in Country.objects.all()}
    
    for old_ds in Dataset_Old.objects.exclude(countries_covered__isnull=True):
        for country_code in old_ds.countries_covered:
            if country_code in country_mapping:
                relationship = DatasetCountry(
                    dataset_id=old_ds.id,
                    country_id=country_mapping[country_code],
                    coverage_percentage=100.0,  # Default, will be refined in Phase 3
                    auto_detected=False
                )
                country_relationships.append(relationship)
        
        if len(country_relationships) >= 1000:
            DatasetCountry.objects.bulk_create(country_relationships, ignore_conflicts=True)
            country_relationships = []
    
    if country_relationships:
        DatasetCountry.objects.bulk_create(country_relationships, ignore_conflicts=True)
```

#### 2.4 Usage Statistics
```python
def migrate_usage_statistics():
    """Migrate usage statistics to separate table"""
    usage_records = []
    
    for old_ds in Dataset_Old.objects.all():
        usage = DatasetUsage(
            dataset_id=old_ds.id,
            view_count=old_ds.view_count or 0,
            download_count=old_ds.download_count or 0,
            last_accessed=old_ds.last_accessed,
            popularity_score=calculate_popularity_score(old_ds)
        )
        usage_records.append(usage)
        
        if len(usage_records) >= 1000:
            DatasetUsage.objects.bulk_create(usage_records)
            usage_records = []
    
    if usage_records:
        DatasetUsage.objects.bulk_create(usage_records)
```

### Data Validation

#### 2.1 Record Count Validation
```sql
-- Validate record counts match
WITH migration_summary AS (
    SELECT 
        'datasets_dataset' as table_name,
        (SELECT count(*) FROM datasets_dataset) as new_count,
        (SELECT count(*) FROM datasets_dataset_old) as old_count
    UNION ALL
    SELECT 
        'datasets_datasetcoverage',
        (SELECT count(*) FROM datasets_datasetcoverage),
        (SELECT count(*) FROM datasets_dataset_old WHERE geometry IS NOT NULL)
    UNION ALL
    SELECT 
        'datasets_datasetusage',
        (SELECT count(*) FROM datasets_datasetusage),
        (SELECT count(*) FROM datasets_dataset_old)
)
SELECT *, 
       CASE WHEN new_count = old_count THEN 'PASS' ELSE 'FAIL' END as validation_status
FROM migration_summary;
```

#### 2.2 Data Integrity Validation
```sql
-- Validate foreign key integrity
SELECT 
    'datasets_datasetcoverage' as table_name,
    count(*) as orphaned_records
FROM datasets_datasetcoverage dc
LEFT JOIN datasets_dataset d ON d.id = dc.dataset_id
WHERE d.id IS NULL

UNION ALL

SELECT 
    'datasets_datasetusage',
    count(*)
FROM datasets_datasetusage du
LEFT JOIN datasets_dataset d ON d.id = du.dataset_id
WHERE d.id IS NULL;
```

### Performance Monitoring

#### 2.1 Migration Performance Tracking
```python
def track_migration_performance():
    """Track migration performance metrics"""
    start_time = time.time()
    
    # Execute migration step
    migrate_dataset_core()
    
    end_time = time.time()
    duration = end_time - start_time
    
    # Record metrics
    MigrationMetric.objects.create(
        phase='phase_2',
        step='dataset_core_migration',
        duration_seconds=duration,
        records_processed=Dataset.objects.count(),
        throughput_per_second=Dataset.objects.count() / duration
    )
```

## Phase 3: GlobalGazetteer Integration

### Overview
Integrate with GlobalGazetteer for accurate country detection and spatial analysis, refining country coverage percentages and implementing auto-classification.

### Integration Steps

#### 3.1 Country Detection Enhancement
```python
def enhance_country_detection():
    """Use spatial joins to improve country detection accuracy"""
    
    query = """
    WITH spatial_intersections AS (
        SELECT 
            dc.dataset_id,
            c.id as country_id,
            c.alpha_3,
            ST_Area(ST_Intersection(dc.geometry, c.geometry)) as intersection_area,
            ST_Area(dc.geometry) as dataset_area
        FROM datasets_datasetcoverage dc
        CROSS JOIN datasets_country c
        WHERE ST_Intersects(dc.geometry, c.geometry)
    )
    INSERT INTO datasets_datasetcountry (dataset_id, country_id, coverage_percentage, auto_detected, detection_confidence)
    SELECT 
        dataset_id,
        country_id,
        LEAST(100.0, (intersection_area / NULLIF(dataset_area, 0)) * 100) as coverage_percentage,
        TRUE as auto_detected,
        CASE 
            WHEN intersection_area / dataset_area > 0.95 THEN 0.95
            WHEN intersection_area / dataset_area > 0.5 THEN 0.8
            ELSE 0.6
        END as detection_confidence
    FROM spatial_intersections
    WHERE intersection_area / dataset_area > 0.01  -- Minimum 1% coverage
    ON CONFLICT (dataset_id, country_id) 
    DO UPDATE SET 
        coverage_percentage = EXCLUDED.coverage_percentage,
        auto_detected = TRUE,
        detection_confidence = EXCLUDED.detection_confidence;
    """
    
    with connection.cursor() as cursor:
        cursor.execute(query)
        print(f"Enhanced country detection for {cursor.rowcount} relationships")
```

#### 3.2 Auto-Classification Implementation
```python
def implement_auto_classification():
    """Implement geographic feature-based auto-classification"""
    
    for dataset in Dataset.objects.filter(datasetcoverage__isnull=False):
        # Analyze GlobalGazetteer features within dataset coverage
        feature_analysis = analyze_geographic_features(dataset.id)
        
        for feature_type, confidence in feature_analysis.items():
            # Map features to classifications
            classifications = get_classifications_for_feature(feature_type)
            
            for classification in classifications:
                DatasetClassification.objects.get_or_create(
                    dataset=dataset,
                    classification=classification,
                    defaults={
                        'confidence_score': confidence,
                        'auto_assigned': True
                    }
                )

def analyze_geographic_features(dataset_id):
    """Analyze geographic features within dataset coverage"""
    query = """
    SELECT 
        gg.feature_type,
        count(*) as feature_count,
        avg(gg.importance_score) as avg_importance
    FROM global_gazetteer gg
    JOIN datasets_datasetcoverage dc ON ST_Intersects(gg.geometry, dc.geometry)
    WHERE dc.dataset_id = %s
    GROUP BY gg.feature_type
    HAVING count(*) > 5  -- Minimum feature threshold
    ORDER BY feature_count DESC, avg_importance DESC;
    """
    
    with connection.cursor() as cursor:
        cursor.execute(query, [dataset_id])
        results = cursor.fetchall()
        
        # Convert to confidence scores
        feature_analysis = {}
        total_features = sum(row[1] for row in results)
        
        for feature_type, count, avg_importance in results:
            # Calculate confidence based on feature density and importance
            density_score = min(1.0, count / max(total_features, 1))
            importance_score = min(1.0, avg_importance / 10.0)  # Normalize to 0-1
            
            feature_analysis[feature_type] = (density_score + importance_score) / 2
        
        return feature_analysis
```

### Validation Procedures

#### 3.1 Country Detection Accuracy
```sql
-- Validate country detection accuracy
WITH detection_summary AS (
    SELECT 
        dc.dataset_id,
        count(*) as detected_countries,
        avg(dc.coverage_percentage) as avg_coverage,
        sum(CASE WHEN dc.auto_detected THEN 1 ELSE 0 END) as auto_detected_count
    FROM datasets_datasetcountry dc
    GROUP BY dc.dataset_id
)
SELECT 
    count(*) as total_datasets,
    avg(detected_countries) as avg_countries_per_dataset,
    avg(avg_coverage) as avg_coverage_percentage,
    sum(auto_detected_count) as total_auto_detections
FROM detection_summary;
```

#### 3.2 Classification Quality Assessment
```sql
-- Assess auto-classification quality
SELECT 
    c.scheme,
    count(*) as total_assignments,
    avg(dc.confidence_score) as avg_confidence,
    count(*) FILTER (WHERE dc.auto_assigned = TRUE) as auto_assignments,
    count(*) FILTER (WHERE dc.validated_by IS NOT NULL) as validated_assignments
FROM datasets_datasetclassification dc
JOIN datasets_classification c ON c.id = dc.classification_id
GROUP BY c.scheme
ORDER BY total_assignments DESC;
```

## Phase 4: Model Updates

### Overview
Update Django models to work with the normalised database structure while maintaining backward compatibility.

### Model Implementation

#### 4.1 Core Model Updates
```python
# datasets/models/normalized_schema.py

class Dataset(models.Model):
    """Core dataset model with essential fields only"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    provider = models.CharField(max_length=100)
    source_id = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    search_vector = SearchVectorField(null=True)
    
    objects = DatasetManager()
    
    class Meta:
        db_table = 'datasets_dataset'
        unique_together = [('provider', 'source_id')]
        indexes = [
            models.Index(fields=['provider']),
            models.Index(fields=['created_at']),
            GinIndex(fields=['search_vector']),
        ]
    
    # Backward compatibility properties
    @property
    def countries_covered(self):
        """Maintain compatibility with ArrayField access pattern"""
        return list(self.countries.values_list('alpha_3', flat=True))
    
    @property 
    def view_count(self):
        """Access usage statistics"""
        return getattr(self.usage, 'view_count', 0)
    
    @property
    def download_count(self):
        """Access usage statistics"""
        return getattr(self.usage, 'download_count', 0)


class DatasetCoverage(models.Model):
    """Spatial coverage information"""
    dataset = models.OneToOneField(Dataset, on_delete=models.CASCADE, primary_key=True)
    geometry = models.GeometryField(srid=4326, null=True, blank=True)
    bbox = models.PolygonField(srid=4326, null=True, blank=True)
    area_km2 = models.DecimalField(max_digits=15, decimal_places=6, null=True, blank=True)
    centroid = models.PointField(srid=4326, null=True, blank=True)
    
    class Meta:
        db_table = 'datasets_datasetcoverage'


class DatasetCountry(models.Model):
    """Many-to-many relationship with coverage percentages"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE)
    country = models.ForeignKey('Country', on_delete=models.CASCADE)
    coverage_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    auto_detected = models.BooleanField(default=False)
    detection_confidence = models.DecimalField(max_digits=4, decimal_places=3, null=True)
    
    class Meta:
        db_table = 'datasets_datasetcountry'
        unique_together = [('dataset', 'country')]
```

#### 4.2 Manager and QuerySet Updates
```python
class DatasetQuerySet(models.QuerySet):
    """Optimised querysets with prefetching"""
    
    def with_full_data(self):
        """Prefetch all related data for complete dataset representation"""
        return self.select_related(
            'coverage', 'usage', 'metadata'
        ).prefetch_related(
            'countries', 'classifications', 'endpoints'
        )
    
    def with_spatial_data(self):
        """Prefetch spatial-related data"""
        return self.select_related('coverage').prefetch_related('countries')
    
    def with_search_data(self):
        """Prefetch data needed for search results"""
        return self.select_related('usage').prefetch_related(
            'classifications__classification',
            'countries__country'
        )
    
    def active(self):
        """Filter to active datasets only"""
        return self.filter(is_active=True)
    
    def by_provider(self, provider):
        """Filter by data provider"""
        return self.filter(provider=provider)
    
    def with_country(self, country_code):
        """Filter datasets covering specific country"""
        return self.filter(countries__country__alpha_3=country_code)
    
    def with_classification(self, scheme, code):
        """Filter by classification"""
        return self.filter(
            classifications__classification__scheme=scheme,
            classifications__classification__code=code
        )


class DatasetManager(models.Manager):
    """Custom manager with optimised queries"""
    
    def get_queryset(self):
        return DatasetQuerySet(self.model, using=self._db)
    
    def with_full_data(self):
        return self.get_queryset().with_full_data()
    
    def active(self):
        return self.get_queryset().active()
    
    def search(self, query):
        """Full-text search using pre-computed search vectors"""
        search_query = SearchQuery(query)
        return self.get_queryset().filter(
            search_vector=search_query
        ).annotate(
            rank=SearchRank(F('search_vector'), search_query)
        ).order_by('-rank')
```

### Backward Compatibility

#### 4.1 Legacy Model Proxy
```python
class LegacyDataset(Dataset):
    """Proxy model for backward compatibility"""
    
    class Meta:
        proxy = True
    
    @property
    def all_fields_as_dict(self):
        """Return data in legacy format"""
        data = {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'provider': self.provider,
            'source_id': self.source_id,
            'countries_covered': self.countries_covered,
            'view_count': self.view_count,
            'download_count': self.download_count,
        }
        
        # Add spatial data if available
        if hasattr(self, 'coverage') and self.coverage:
            data.update({
                'geometry': self.coverage.geometry,
                'bbox': self.coverage.bbox,
                'area_km2': self.coverage.area_km2,
                'centroid': self.coverage.centroid,
            })
        
        # Add classification codes
        classification_codes = list(
            self.classifications.values_list('classification__code', flat=True)
        )
        data['classification_codes'] = classification_codes
        
        return data
```

### Testing Strategy

#### 4.1 Model Tests
```python
# tests/test_normalized_models.py

class TestNormalizedModels(TestCase):
    """Test suite for normalised models"""
    
    def test_dataset_creation_with_relationships(self):
        """Test creating dataset with all relationships"""
        dataset = Dataset.objects.create(
            title="Test Dataset",
            provider="test_provider",
            source_id="test_001"
        )
        
        # Create coverage
        coverage = DatasetCoverage.objects.create(
            dataset=dataset,
            area_km2=1000.0
        )
        
        # Create country relationship
        country = Country.objects.get(alpha_3='GBR')
        DatasetCountry.objects.create(
            dataset=dataset,
            country=country,
            coverage_percentage=75.0
        )
        
        # Test relationships
        self.assertEqual(dataset.coverage.area_km2, 1000.0)
        self.assertEqual(len(dataset.countries_covered), 1)
        self.assertIn('GBR', dataset.countries_covered)
    
    def test_backward_compatibility_properties(self):
        """Test that legacy properties still work"""
        dataset = self.create_test_dataset_with_legacy_data()
        
        # Test legacy property access
        self.assertIsInstance(dataset.countries_covered, list)
        self.assertIsInstance(dataset.view_count, int)
        self.assertIsInstance(dataset.download_count, int)
    
    def test_queryset_optimisations(self):
        """Test that querysets are properly optimised"""
        with self.assertNumQueries(3):  # Should be minimal queries with prefetch
            datasets = Dataset.objects.with_full_data()[:10]
            for dataset in datasets:
                _ = dataset.countries_covered  # Should not trigger additional queries
                _ = dataset.view_count
```

#### 4.2 Performance Tests
```python
def test_query_performance_comparison(self):
    """Compare query performance between old and new models"""
    
    # Measure legacy query performance
    start_time = time.time()
    legacy_results = list(LegacyDatasetOld.objects.filter(is_active=True)[:100])
    legacy_time = time.time() - start_time
    
    # Measure new query performance
    start_time = time.time()
    new_results = list(Dataset.objects.active().with_search_data()[:100])
    new_time = time.time() - start_time
    
    # Assert performance improvement
    self.assertLess(new_time, legacy_time * 0.8)  # At least 20% improvement
    self.assertEqual(len(legacy_results), len(new_results))
```

## Phase 5: API Updates

### Overview
Update API views, serializers, and filters to work efficiently with the normalised database structure while maintaining backward compatibility.

### Serializer Updates

#### 5.1 Optimised Dataset Serializer
```python
# datasets/datasets_serializers.py

class DatasetSerializer(serializers.ModelSerializer):
    """Optimised serializer for normalised schema"""
    
    # Computed fields using prefetched data
    countries_covered = serializers.SerializerMethodField()
    view_count = serializers.SerializerMethodField()
    download_count = serializers.SerializerMethodField()
    endpoints = DatasetEndpointSerializer(many=True, read_only=True)
    spatial_coverage = serializers.SerializerMethodField()
    classifications = serializers.SerializerMethodField()
    
    class Meta:
        model = Dataset
        fields = [
            'id', 'title', 'description', 'provider', 'source_id',
            'created_at', 'updated_at', 'is_active',
            'countries_covered', 'view_count', 'download_count',
            'endpoints', 'spatial_coverage', 'classifications'
        ]
    
    def get_countries_covered(self, obj):
        """Get country codes with coverage percentages"""
        if hasattr(obj, '_prefetched_countries'):
            return [
                {
                    'code': rel.country.alpha_3,
                    'name': rel.country.name,
                    'coverage_percentage': float(rel.coverage_percentage)
                }
                for rel in obj._prefetched_countries
            ]
        return [country.alpha_3 for country in obj.countries.all()]
    
    def get_view_count(self, obj):
        """Get view count from usage statistics"""
        return getattr(obj.usage, 'view_count', 0) if hasattr(obj, 'usage') else 0
    
    def get_spatial_coverage(self, obj):
        """Get spatial coverage information"""
        if hasattr(obj, 'coverage') and obj.coverage:
            return {
                'area_km2': float(obj.coverage.area_km2) if obj.coverage.area_km2 else None,
                'bbox': obj.coverage.bbox.coords if obj.coverage.bbox else None,
                'centroid': obj.coverage.centroid.coords if obj.coverage.centroid else None
            }
        return None
    
    def get_classifications(self, obj):
        """Get classification information"""
        if hasattr(obj, '_prefetched_classifications'):
            return [
                {
                    'scheme': rel.classification.scheme,
                    'code': rel.classification.code,
                    'label': rel.classification.label,
                    'confidence_score': float(rel.confidence_score) if rel.confidence_score else None
                }
                for rel in obj._prefetched_classifications
            ]
        return []


class DatasetListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views"""
    
    countries_covered = serializers.StringRelatedField(
        source='countries.values_list("alpha_3", flat=True)', 
        many=True, 
        read_only=True
    )
    view_count = serializers.IntegerField(source='usage.view_count', read_only=True)
    
    class Meta:
        model = Dataset
        fields = [
            'id', 'title', 'provider', 'created_at', 
            'countries_covered', 'view_count'
        ]
```

#### 5.2 Performance-Optimised ViewSets
```python
# datasets/datasets_views.py

class DatasetViewSet(viewsets.ModelViewSet):
    """Optimised dataset viewset with efficient queries"""
    
    serializer_class = DatasetSerializer
    filter_backends = [
        DjangoFilterBackend, 
        filters.SearchFilter, 
        filters.OrderingFilter
    ]
    filterset_class = DatasetFilterSet
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'usage__popularity_score']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Return optimised queryset based on action"""
        base_queryset = Dataset.objects.active()
        
        if self.action == 'list':
            return base_queryset.select_related(
                'usage'
            ).prefetch_related(
                'countries__country'
            )
        
        elif self.action in ['retrieve', 'partial_update', 'update']:
            return base_queryset.with_full_data()
        
        return base_queryset
    
    def get_serializer_class(self):
        """Return appropriate serializer for action"""
        if self.action == 'list':
            return DatasetListSerializer
        return DatasetSerializer
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """Enhanced search with faceted filtering"""
        query = request.query_params.get('q', '')
        countries = request.query_params.getlist('country')
        classifications = request.query_params.getlist('classification')
        
        # Build base search query
        queryset = Dataset.objects.search(query) if query else Dataset.objects.active()
        
        # Apply faceted filters
        if countries:
            queryset = queryset.filter(countries__country__alpha_3__in=countries)
        
        if classifications:
            queryset = queryset.filter(
                classifications__classification__code__in=classifications
            )
        
        # Optimise for search results
        queryset = queryset.with_search_data().distinct()
        
        # Paginate results
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = DatasetListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = DatasetListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def facets(self, request):
        """Return available facets for filtering"""
        base_queryset = Dataset.objects.active()
        
        # Apply search filter if provided
        query = request.query_params.get('q', '')
        if query:
            base_queryset = Dataset.objects.search(query)
        
        facets = {
            'countries': self._get_country_facets(base_queryset),
            'classifications': self._get_classification_facets(base_queryset),
            'providers': self._get_provider_facets(base_queryset)
        }
        
        return Response(facets)
    
    def _get_country_facets(self, queryset):
        """Get country facets with counts"""
        return queryset.values(
            'countries__country__alpha_3',
            'countries__country__name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')[:20]
    
    def _get_classification_facets(self, queryset):
        """Get classification facets with counts"""
        return queryset.values(
            'classifications__classification__scheme',
            'classifications__classification__code',
            'classifications__classification__label'
        ).annotate(
            count=Count('id')
        ).order_by('classifications__classification__scheme', '-count')[:50]
```

### Filter Updates

#### 5.1 Enhanced FilterSet
```python
# datasets/filters.py

class DatasetFilterSet(django_filters.FilterSet):
    """Enhanced filters for normalised schema"""
    
    # Text search
    search = django_filters.CharFilter(method='filter_search')
    
    # Country filtering
    countries = django_filters.BaseInFilter(
        field_name='countries__country__alpha_3',
        lookup_expr='in'
    )
    
    country_coverage_min = django_filters.NumberFilter(
        field_name='countries__coverage_percentage',
        lookup_expr='gte'
    )
    
    # Classification filtering
    classification_scheme = django_filters.CharFilter(
        field_name='classifications__classification__scheme'
    )
    
    classification_codes = django_filters.BaseInFilter(
        field_name='classifications__classification__code',
        lookup_expr='in'
    )
    
    # Spatial filtering
    bbox = django_filters.CharFilter(method='filter_bbox')
    intersects = django_filters.CharFilter(method='filter_intersects')
    
    # Usage filtering
    min_popularity = django_filters.NumberFilter(
        field_name='usage__popularity_score',
        lookup_expr='gte'
    )
    
    class Meta:
        model = Dataset
        fields = {
            'provider': ['exact', 'in'],
            'created_at': ['gte', 'lte'],
            'updated_at': ['gte', 'lte'],
            'is_active': ['exact']
        }
    
    def filter_search(self, queryset, name, value):
        """Full-text search using search vectors"""
        if value:
            search_query = SearchQuery(value)
            return queryset.filter(search_vector=search_query).annotate(
                rank=SearchRank(F('search_vector'), search_query)
            ).order_by('-rank')
        return queryset
    
    def filter_bbox(self, queryset, name, value):
        """Filter by bounding box intersection"""
        try:
            # Parse bbox: "minx,miny,maxx,maxy"
            coords = [float(x) for x in value.split(',')]
            if len(coords) == 4:
                bbox_polygon = Polygon.from_bbox(coords)
                return queryset.filter(
                    coverage__geometry__intersects=bbox_polygon
                )
        except (ValueError, TypeError):
            pass
        return queryset
    
    def filter_intersects(self, queryset, name, value):
        """Filter by geometry intersection"""
        try:
            # Expect WKT or GeoJSON
            geometry = GEOSGeometry(value)
            return queryset.filter(
                coverage__geometry__intersects=geometry
            )
        except (ValueError, GEOSException):
            pass
        return queryset
```

### Performance Testing

#### 5.1 API Performance Tests
```python
# tests/test_api_performance.py

class TestAPIPerformance(TestCase):
    """Test API performance with normalised schema"""
    
    def setUp(self):
        """Create test data"""
        self.datasets = self.create_test_datasets(100)
        self.client = APIClient()
    
    def test_list_endpoint_performance(self):
        """Test dataset list endpoint performance"""
        with self.assertMaxQueries(5):  # Should be minimal queries
            response = self.client.get('/api/datasets/datasets/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.data['results']), 20)  # Default page size
    
    def test_search_endpoint_performance(self):
        """Test search endpoint performance"""
        with self.assertMaxQueries(8):
            response = self.client.get('/api/datasets/datasets/search/', {
                'q': 'test',
                'country': ['GBR', 'USA'],
                'classification': ['environment', 'transport']
            })
            self.assertEqual(response.status_code, 200)
    
    def test_facets_endpoint_performance(self):
        """Test facets endpoint performance"""
        with self.assertMaxQueries(6):
            response = self.client.get('/api/datasets/datasets/facets/')
            self.assertEqual(response.status_code, 200)
            self.assertIn('countries', response.data)
            self.assertIn('classifications', response.data)
    
    def test_retrieve_endpoint_performance(self):
        """Test dataset detail endpoint performance"""
        dataset = self.datasets[0]
        with self.assertMaxQueries(4):
            response = self.client.get(f'/api/datasets/datasets/{dataset.id}/')
            self.assertEqual(response.status_code, 200)
            self.assertIn('countries_covered', response.data)
            self.assertIn('spatial_coverage', response.data)
```

## Phase 6: Harvester Updates

### Overview
Update the harvester system to populate the normalised database schema with proper relationship management and data quality validation.

### BaseHarvester Updates

#### 6.1 Enhanced Base Harvester
```python
# datasets/harvesters/base_harvester.py

class HarvestedDatasetParts:
    """Container for normalised dataset components"""
    
    def __init__(self):
        self.dataset_data = {}
        self.coverage_data = {}
        self.endpoints = []
        self.countries = []
        self.classifications = []
        self.usage_data = {}
        self.metadata = {}
    
    def validate(self):
        """Validate all components before saving"""
        errors = []
        
        # Validate required dataset fields
        required_fields = ['title', 'provider', 'source_id']
        for field in required_fields:
            if not self.dataset_data.get(field):
                errors.append(f"Missing required field: {field}")
        
        # Validate country codes
        valid_countries = set(Country.objects.values_list('alpha_3', flat=True))
        for country_data in self.countries:
            if country_data.get('alpha_3') not in valid_countries:
                errors.append(f"Invalid country code: {country_data.get('alpha_3')}")
        
        # Validate endpoint types
        valid_endpoint_types = ['WMS', 'WFS', 'WCS', 'WMTS', 'API', 'DOWNLOAD', 'PORTAL']
        for endpoint in self.endpoints:
            if endpoint.get('endpoint_type') not in valid_endpoint_types:
                errors.append(f"Invalid endpoint type: {endpoint.get('endpoint_type')}")
        
        return errors


class BaseHarvester:
    """Enhanced base harvester for normalised schema"""
    
    def __init__(self, provider_name):
        self.provider_name = provider_name
        self.country_mapper = CountryMapper()
        self.classification_mapper = ClassificationMapper()
        self.stats = {
            'processed': 0,
            'created': 0,
            'updated': 0,
            'errors': 0
        }
    
    def process_dataset(self, raw_data):
        """Process raw harvested data into normalised components"""
        parts = HarvestedDatasetParts()
        
        # Extract core dataset information
        parts.dataset_data = self.extract_dataset_data(raw_data)
        
        # Extract spatial coverage
        parts.coverage_data = self.extract_spatial_data(raw_data)
        
        # Extract endpoints
        parts.endpoints = self.extract_endpoints(raw_data)
        
        # Map countries
        parts.countries = self.map_countries(raw_data)
        
        # Map classifications
        parts.classifications = self.map_classifications(raw_data)
        
        # Extract usage data
        parts.usage_data = self.extract_usage_data(raw_data)
        
        # Extract provider metadata
        parts.metadata = self.extract_metadata(raw_data)
        
        return parts
    
    def save_dataset_parts(self, parts):
        """Save all dataset components in a transaction"""
        validation_errors = parts.validate()
        if validation_errors:
            raise ValidationError(validation_errors)
        
        with transaction.atomic():
            # Create or update core dataset
            dataset, created = Dataset.objects.update_or_create(
                provider=self.provider_name,
                source_id=parts.dataset_data['source_id'],
                defaults=parts.dataset_data
            )
            
            # Create or update coverage
            if parts.coverage_data:
                DatasetCoverage.objects.update_or_create(
                    dataset=dataset,
                    defaults=parts.coverage_data
                )
            
            # Create or update usage statistics
            if parts.usage_data:
                DatasetUsage.objects.update_or_create(
                    dataset=dataset,
                    defaults=parts.usage_data
                )
            
            # Create or update metadata
            if parts.metadata:
                DatasetMetadata.objects.update_or_create(
                    dataset=dataset,
                    defaults=parts.metadata
                )
            
            # Update endpoints
            self.update_endpoints(dataset, parts.endpoints)
            
            # Update country relationships
            self.update_country_relationships(dataset, parts.countries)
            
            # Update classification relationships
            self.update_classification_relationships(dataset, parts.classifications)
            
            return dataset, created
    
    def update_endpoints(self, dataset, endpoint_data):
        """Update dataset endpoints"""
        # Remove existing endpoints not in new data
        existing_urls = set(
            dataset.endpoints.values_list('url', flat=True)
        )
        new_urls = set(ep['url'] for ep in endpoint_data)
        
        # Delete removed endpoints
        dataset.endpoints.filter(url__in=existing_urls - new_urls).delete()
        
        # Create or update endpoints
        for ep_data in endpoint_data:
            DatasetEndpoint.objects.update_or_create(
                dataset=dataset,
                url=ep_data['url'],
                defaults=ep_data
            )
    
    def update_country_relationships(self, dataset, country_data):
        """Update dataset-country relationships"""
        # Get existing relationships
        existing_countries = set(
            dataset.countries.values_list('country__alpha_3', flat=True)
        )
        new_countries = set(c['alpha_3'] for c in country_data)
        
        # Remove countries no longer present
        DatasetCountry.objects.filter(
            dataset=dataset,
            country__alpha_3__in=existing_countries - new_countries
        ).delete()
        
        # Create or update country relationships
        for country_info in country_data:
            country = Country.objects.get(alpha_3=country_info['alpha_3'])
            DatasetCountry.objects.update_or_create(
                dataset=dataset,
                country=country,
                defaults={
                    'coverage_percentage': country_info.get('coverage_percentage', 100.0),
                    'auto_detected': country_info.get('auto_detected', False)
                }
            )
    
    def update_classification_relationships(self, dataset, classification_data):
        """Update dataset classification relationships"""
        # Remove existing auto-assigned classifications
        DatasetClassification.objects.filter(
            dataset=dataset,
            auto_assigned=True
        ).delete()
        
        # Create new classification relationships
        for class_info in classification_data:
            classification = Classification.objects.get(
                scheme=class_info['scheme'],
                code=class_info['code']
            )
            DatasetClassification.objects.create(
                dataset=dataset,
                classification=classification,
                confidence_score=class_info.get('confidence_score', 1.0),
                auto_assigned=class_info.get('auto_assigned', True)
            )
```

#### 6.2 Data Mapping Utilities
```python
# datasets/harvesters/mappers.py

class CountryMapper:
    """Maps various country code formats to standardised alpha-3 codes"""
    
    def __init__(self):
        # Load country mapping cache
        self._country_cache = {
            country.alpha_3: country for country in Country.objects.all()
        }
        self._alpha2_mapping = {
            country.alpha_2: country.alpha_3 
            for country in Country.objects.exclude(alpha_2__isnull=True)
        }
        self._name_mapping = {
            country.name.lower(): country.alpha_3
            for country in Country.objects.all()
        }
    
    def map_country_codes(self, country_input):
        """Map various country formats to alpha-3 codes"""
        if not country_input:
            return []
        
        mapped_countries = []
        
        if isinstance(country_input, str):
            country_input = [country_input]
        
        for country in country_input:
            alpha_3 = self._resolve_country(country.strip())
            if alpha_3:
                mapped_countries.append({
                    'alpha_3': alpha_3,
                    'coverage_percentage': 100.0,
                    'auto_detected': False
                })
        
        return mapped_countries
    
    def _resolve_country(self, country_value):
        """Resolve a single country value to alpha-3 code"""
        country_value = country_value.strip()
        
        # Check if already alpha-3
        if len(country_value) == 3 and country_value.upper() in self._country_cache:
            return country_value.upper()
        
        # Check if alpha-2
        if len(country_value) == 2 and country_value.upper() in self._alpha2_mapping:
            return self._alpha2_mapping[country_value.upper()]
        
        # Check by name
        name_lower = country_value.lower()
        if name_lower in self._name_mapping:
            return self._name_mapping[name_lower]
        
        # Try partial name matching
        for name, alpha_3 in self._name_mapping.items():
            if name_lower in name or name in name_lower:
                return alpha_3
        
        return None
    
    def detect_countries_spatially(self, geometry):
        """Detect countries using spatial intersection"""
        if not geometry:
            return []
        
        query = """
        SELECT 
            c.alpha_3,
            ST_Area(ST_Intersection(%s, c.geometry)) / ST_Area(%s) * 100 as coverage_pct
        FROM datasets_country c
        WHERE ST_Intersects(%s, c.geometry)
          AND ST_Area(ST_Intersection(%s, c.geometry)) / ST_Area(%s) > 0.01
        ORDER BY coverage_pct DESC;
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [geometry, geometry, geometry, geometry, geometry])
            results = cursor.fetchall()
        
        return [
            {
                'alpha_3': alpha_3,
                'coverage_percentage': float(coverage_pct),
                'auto_detected': True
            }
            for alpha_3, coverage_pct in results
        ]


class ClassificationMapper:
    """Maps harvester metadata to standardised classifications"""
    
    def __init__(self):
        self._classification_cache = {}
        self._load_classification_mappings()
    
    def _load_classification_mappings(self):
        """Load classification mappings from database"""
        classifications = Classification.objects.select_related('parent')
        
        for classification in classifications:
            scheme_cache = self._classification_cache.setdefault(
                classification.scheme, {}
            )
            scheme_cache[classification.code.lower()] = classification
            scheme_cache[classification.label.lower()] = classification
    
    def map_keywords_to_classifications(self, keywords, themes=None):
        """Map keywords and themes to classifications"""
        classifications = []
        
        if not keywords and not themes:
            return classifications
        
        all_terms = []
        if keywords:
            all_terms.extend(keywords if isinstance(keywords, list) else [keywords])
        if themes:
            all_terms.extend(themes if isinstance(themes, list) else [themes])
        
        # Map to different classification schemes
        for term in all_terms:
            term_lower = term.lower().strip()
            
            # Try ISO 19115 mapping
            iso_match = self._find_classification('ISO_19115', term_lower)
            if iso_match:
                classifications.append({
                    'scheme': 'ISO_19115',
                    'code': iso_match.code,
                    'confidence_score': 0.9,
                    'auto_assigned': True
                })
            
            # Try INSPIRE mapping
            inspire_match = self._find_classification('INSPIRE', term_lower)
            if inspire_match:
                classifications.append({
                    'scheme': 'INSPIRE',
                    'code': inspire_match.code,
                    'confidence_score': 0.85,
                    'auto_assigned': True
                })
            
            # Create theme classification
            theme_classification = self._get_or_create_theme(term)
            if theme_classification:
                classifications.append({
                    'scheme': 'THEME',
                    'code': theme_classification.code,
                    'confidence_score': 0.7,
                    'auto_assigned': True
                })
        
        return classifications
    
    def _find_classification(self, scheme, term):
        """Find classification by term in specific scheme"""
        scheme_cache = self._classification_cache.get(scheme, {})
        
        # Direct match
        if term in scheme_cache:
            return scheme_cache[term]
        
        # Partial match
        for key, classification in scheme_cache.items():
            if term in key or key in term:
                return classification
        
        return None
    
    def _get_or_create_theme(self, term):
        """Get or create theme classification"""
        code = term.lower().replace(' ', '_')[:50]
        
        classification, created = Classification.objects.get_or_create(
            scheme='THEME',
            code=code,
            defaults={
                'label': term.title(),
                'description': f'Auto-generated theme: {term}'
            }
        )
        
        # Update cache
        if created:
            scheme_cache = self._classification_cache.setdefault('THEME', {})
            scheme_cache[code] = classification
            scheme_cache[term.lower()] = classification
        
        return classification
```

### Harvester-Specific Updates

#### 6.1 CMR Harvester Updates
```python
# datasets/harvesters/cmr_harvester.py

class CMRHarvester(BaseHarvester):
    """NASA CMR harvester updated for normalised schema"""
    
    def __init__(self):
        super().__init__('CMR')
    
    def extract_endpoints(self, cmr_data):
        """Extract access endpoints from CMR data"""
        endpoints = []
        
        # Extract OPeNDAP endpoints
        opendap_urls = cmr_data.get('opendap_urls', [])
        for url in opendap_urls:
            endpoints.append({
                'endpoint_type': 'API',
                'url': url,
                'format_type': 'NetCDF',
                'access_method': 'OPeNDAP',
                'is_primary': len(endpoints) == 0
            })
        
        # Extract download URLs
        download_urls = cmr_data.get('download_urls', [])
        for url in download_urls:
            endpoints.append({
                'endpoint_type': 'DOWNLOAD',
                'url': url,
                'format_type': self._detect_format_from_url(url),
                'access_method': 'HTTP',
                'is_primary': len(endpoints) == 0 and not opendap_urls
            })
        
        # Extract web service endpoints
        services = cmr_data.get('services', [])
        for service in services:
            if service.get('type') == 'WMS':
                endpoints.append({
                    'endpoint_type': 'WMS',
                    'url': service.get('url'),
                    'format_type': 'XML',
                    'access_method': 'OGC_WMS'
                })
        
        return endpoints
    
    def extract_spatial_data(self, cmr_data):
        """Extract spatial coverage from CMR metadata"""
        spatial_data = {}
        
        # Get bounding box
        bbox = cmr_data.get('bounding_box')
        if bbox:
            # Convert CMR bbox format to polygon
            geometry = Polygon.from_bbox([
                bbox['west'], bbox['south'],
                bbox['east'], bbox['north']
            ])
            spatial_data['geometry'] = geometry
            spatial_data['bbox'] = geometry
            spatial_data['centroid'] = geometry.centroid
            
            # Calculate area
            # Transform to equal-area projection for accurate area calculation
            geod = pyproj.Geod(ellps='WGS84')
            area_m2, _ = geod.geometry_area_perimeter(geometry)
            spatial_data['area_km2'] = abs(area_m2) / 1_000_000  # Convert to km²
        
        return spatial_data
    
    def map_countries(self, cmr_data):
        """Map CMR location keywords to countries"""
        countries = []
        
        # Use location keywords
        location_keywords = cmr_data.get('location_keywords', [])
        mapped_countries = self.country_mapper.map_country_codes(location_keywords)
        countries.extend(mapped_countries)
        
        # Use spatial detection if geometry available
        spatial_data = self.extract_spatial_data(cmr_data)
        if spatial_data.get('geometry'):
            spatial_countries = self.country_mapper.detect_countries_spatially(
                spatial_data['geometry']
            )
            
            # Merge spatial and keyword-based country detection
            existing_codes = {c['alpha_3'] for c in countries}
            for spatial_country in spatial_countries:
                if spatial_country['alpha_3'] not in existing_codes:
                    countries.append(spatial_country)
        
        return countries
    
    def map_classifications(self, cmr_data):
        """Map CMR keywords to classifications"""
        keywords = cmr_data.get('science_keywords', [])
        themes = cmr_data.get('themes', [])
        
        return self.classification_mapper.map_keywords_to_classifications(
            keywords, themes
        )
```

### Error Handling and Validation

#### 6.1 Comprehensive Error Handling
```python
class HarvesterError(Exception):
    """Base exception for harvester errors"""
    pass

class ValidationError(HarvesterError):
    """Validation error during harvesting"""
    pass

class DataMappingError(HarvesterError):
    """Error during data mapping"""
    pass

# Enhanced error handling in base harvester
def harvest_with_error_handling(self, raw_datasets):
    """Harvest datasets with comprehensive error handling"""
    
    for raw_data in raw_datasets:
        try:
            # Process dataset
            parts = self.process_dataset(raw_data)
            
            # Save with validation
            dataset, created = self.save_dataset_parts(parts)
            
            # Update statistics
            if created:
                self.stats['created'] += 1
            else:
                self.stats['updated'] += 1
            self.stats['processed'] += 1
            
            # Log success
            logger.info(f"{'Created' if created else 'Updated'} dataset: {dataset.id}")
            
        except ValidationError as e:
            self.stats['errors'] += 1
            logger.error(f"Validation error for dataset {raw_data.get('id', 'unknown')}: {e}")
            
        except DataMappingError as e:
            self.stats['errors'] += 1
            logger.error(f"Mapping error for dataset {raw_data.get('id', 'unknown')}: {e}")
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Unexpected error for dataset {raw_data.get('id', 'unknown')}: {e}")
            
            # Re-raise in development for debugging
            if settings.DEBUG:
                raise
    
    # Log final statistics
    logger.info(f"Harvesting completed: {self.stats}")
```

## Phase 7: Search Updates

### Overview
Enhance the search system to take advantage of the normalised schema's improved relationship structure and implement advanced search capabilities.

### LocationSearchService Updates

#### 7.1 Enhanced Location Search
```python
# datasets/services/location_search.py

class LocationSearchService:
    """Enhanced location-based search with normalised schema"""
    
    def __init__(self):
        self.geocoder = GeocodingService()
    
    def search_by_location(self, location_query, radius_km=None, exact_match=False):
        """Search datasets by location with enhanced spatial filtering"""
        
        # Geocode the location query
        geocoded = self.geocoder.geocode(location_query)
        if not geocoded:
            return Dataset.objects.none()
        
        point = Point(geocoded['longitude'], geocoded['latitude'], srid=4326)
        
        if exact_match:
            # Find datasets that contain the point
            queryset = Dataset.objects.filter(
                coverage__geometry__contains=point
            )
        else:
            # Find datasets that intersect with point or radius
            if radius_km:
                # Create buffer around point
                search_area = self._create_buffer(point, radius_km)
                queryset = Dataset.objects.filter(
                    coverage__geometry__intersects=search_area
                )
            else:
                # Simple intersection
                queryset = Dataset.objects.filter(
                    coverage__geometry__intersects=point
                )
        
        # Order by relevance (distance from centroid)
        queryset = queryset.annotate(
            distance=Distance('coverage__centroid', point)
        ).order_by('distance')
        
        # Prefetch related data for efficient serialisation
        queryset = queryset.select_related(
            'coverage', 'usage'
        ).prefetch_related(
            'countries__country',
            'classifications__classification'
        )
        
        return queryset
    
    def search_by_country(self, country_codes, min_coverage=0.0):
        """Search datasets by country with coverage filtering"""
        
        if isinstance(country_codes, str):
            country_codes = [country_codes]
        
        queryset = Dataset.objects.filter(
            countries__country__alpha_3__in=country_codes,
            countries__coverage_percentage__gte=min_coverage
        ).distinct()
        
        # Order by coverage percentage and popularity
        queryset = queryset.annotate(
            max_coverage=Max('countries__coverage_percentage'),
            popularity=F('usage__popularity_score')
        ).order_by('-max_coverage', '-popularity')
        
        return queryset
    
    def search_by_bbox(self, bbox_coords):
        """Search datasets by bounding box"""
        try:
            # Create polygon from bbox coordinates
            if len(bbox_coords) == 4:
                bbox_polygon = Polygon.from_bbox(bbox_coords)
                
                queryset = Dataset.objects.filter(
                    coverage__geometry__intersects=bbox_polygon
                )
                
                # Calculate intersection area for relevance scoring
                queryset = queryset.annotate(
                    intersection_area=ST_Area(
                        ST_Intersection('coverage__geometry', bbox_polygon)
                    ),
                    dataset_area=F('coverage__area_km2')
                ).annotate(
                    relevance_score=ExpressionWrapper(
                        F('intersection_area') / F('dataset_area'),
                        output_field=FloatField()
                    )
                ).order_by('-relevance_score')
                
                return queryset
        
        except (ValueError, GEOSException) as e:
            logger.error(f"Invalid bbox coordinates: {bbox_coords}, error: {e}")
            
        return Dataset.objects.none()
    
    def _create_buffer(self, point, radius_km):
        """Create a buffer around a point in kilometres"""
        # Convert to appropriate projected CRS for buffer calculation
        # Use Web Mercator for approximation
        point_3857 = point.transform(3857, clone=True)
        buffer_meters = radius_km * 1000
        buffered_3857 = point_3857.buffer(buffer_meters)
        
        # Transform back to WGS84
        buffered_4326 = buffered_3857.transform(4326, clone=True)
        return buffered_4326


class AdvancedSearchService:
    """Advanced search combining multiple search dimensions"""
    
    def __init__(self):
        self.location_search = LocationSearchService()
    
    def execute_search(self, search_params):
        """Combine text, spatial, and classification search"""
        
        base_queryset = Dataset.objects.active()
        filters = Q()
        annotations = {}
        orderings = []
        
        # Text search
        text_query = search_params.get('q')
        if text_query:
            search_vector_query = SearchQuery(text_query)
            filters &= Q(search_vector=search_vector_query)
            annotations['text_rank'] = SearchRank(F('search_vector'), search_vector_query)
            orderings.append('-text_rank')
        
        # Spatial search
        location = search_params.get('location')
        bbox = search_params.get('bbox')
        countries = search_params.get('countries', [])
        
        if location:
            geocoded = self.location_search.geocoder.geocode(location)
            if geocoded:
                point = Point(geocoded['longitude'], geocoded['latitude'], srid=4326)
                filters &= Q(coverage__geometry__intersects=point)
                annotations['spatial_distance'] = Distance('coverage__centroid', point)
                orderings.append('spatial_distance')
        
        elif bbox:
            try:
                bbox_polygon = Polygon.from_bbox(bbox)
                filters &= Q(coverage__geometry__intersects=bbox_polygon)
            except (ValueError, GEOSException):
                pass
        
        if countries:
            min_coverage = search_params.get('min_country_coverage', 0.0)
            filters &= Q(
                countries__country__alpha_3__in=countries,
                countries__coverage_percentage__gte=min_coverage
            )
        
        # Classification search
        classification_filters = self._build_classification_filters(search_params)
        if classification_filters:
            filters &= classification_filters
        
        # Apply filters and annotations
        queryset = base_queryset.filter(filters)
        
        if annotations:
            queryset = queryset.annotate(**annotations)
        
        # Remove duplicates from joins
        queryset = queryset.distinct()
        
        # Apply ordering
        if orderings:
            queryset = queryset.order_by(*orderings)
        else:
            queryset = queryset.order_by('-usage__popularity_score', '-created_at')
        
        # Optimise query with prefetching
        queryset = queryset.select_related(
            'coverage', 'usage'
        ).prefetch_related(
            'countries__country',
            'classifications__classification',
            'endpoints'
        )
        
        return queryset
    
    def _build_classification_filters(self, search_params):
        """Build classification-based filters"""
        filters = Q()
        
        # Filter by classification schemes and codes
        iso_codes = search_params.get('iso_19115_codes', [])
        if iso_codes:
            filters |= Q(
                classifications__classification__scheme='ISO_19115',
                classifications__classification__code__in=iso_codes
            )
        
        inspire_codes = search_params.get('inspire_codes', [])
        if inspire_codes:
            filters |= Q(
                classifications__classification__scheme='INSPIRE',
                classifications__classification__code__in=inspire_codes
            )
        
        themes = search_params.get('themes', [])
        if themes:
            filters |= Q(
                classifications__classification__scheme='THEME',
                classifications__classification__code__in=themes
            )
        
        # Filter by classification confidence
        min_confidence = search_params.get('min_classification_confidence')
        if min_confidence:
            filters &= Q(classifications__confidence_score__gte=min_confidence)
        
        return filters if filters.children else None
```

### Auto-Classification System

#### 7.1 Geographic Feature Analysis
```python
# datasets/services/auto_classification.py

class AutoClassificationService:
    """Automated classification based on geographic features"""
    
    def __init__(self):
        self.confidence_threshold = 0.6
        self.feature_mappings = self._load_feature_mappings()
    
    def classify_dataset(self, dataset_id):
        """Auto-classify a dataset based on its spatial coverage"""
        
        try:
            dataset = Dataset.objects.get(id=dataset_id)
            
            if not hasattr(dataset, 'coverage') or not dataset.coverage.geometry:
                logger.info(f"Dataset {dataset_id} has no spatial coverage for classification")
                return []
            
            # Analyze geographic features within dataset coverage
            feature_analysis = self._analyze_geographic_features(dataset.coverage.geometry)
            
            # Generate classification suggestions
            suggestions = self._generate_classification_suggestions(feature_analysis)
            
            # Apply high-confidence classifications
            applied_classifications = []
            for suggestion in suggestions:
                if suggestion['confidence_score'] >= self.confidence_threshold:
                    classification, created = self._apply_classification(dataset, suggestion)
                    applied_classifications.append(classification)
            
            logger.info(f"Applied {len(applied_classifications)} auto-classifications to dataset {dataset_id}")
            return applied_classifications
            
        except Dataset.DoesNotExist:
            logger.error(f"Dataset {dataset_id} not found for auto-classification")
            return []
    
    def _analyze_geographic_features(self, geometry):
        """Analyze GlobalGazetteer features within dataset coverage"""
        
        query = """
        WITH feature_analysis AS (
            SELECT 
                gg.feature_class,
                gg.feature_code,
                count(*) as feature_count,
                avg(gg.population) as avg_population,
                avg(gg.elevation) as avg_elevation,
                ST_Area(ST_Intersection(%s, ST_Union(gg.geometry))) / ST_Area(%s) as coverage_ratio
            FROM global_gazetteer gg
            WHERE ST_Intersects(gg.geometry, %s)
            GROUP BY gg.feature_class, gg.feature_code
            HAVING count(*) >= 3  -- Minimum feature threshold
        )
        SELECT 
            feature_class,
            feature_code,
            feature_count,
            avg_population,
            avg_elevation,
            coverage_ratio,
            -- Calculate feature significance score
            (feature_count * coverage_ratio * 
             CASE 
                WHEN avg_population > 100000 THEN 1.5
                WHEN avg_population > 10000 THEN 1.2
                ELSE 1.0
             END) as significance_score
        FROM feature_analysis
        ORDER BY significance_score DESC
        LIMIT 20;
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [geometry, geometry, geometry])
            columns = [desc[0] for desc in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return results
    
    def _generate_classification_suggestions(self, feature_analysis):
        """Generate classification suggestions from feature analysis"""
        suggestions = []
        
        for feature in feature_analysis:
            feature_class = feature['feature_class']
            feature_code = feature['feature_code']
            significance = feature['significance_score']
            
            # Map features to classifications using predefined mappings
            mappings = self.feature_mappings.get(feature_class, {}).get(feature_code, [])
            
            for mapping in mappings:
                # Calculate confidence based on feature significance and mapping strength
                base_confidence = mapping['base_confidence']
                significance_boost = min(0.3, significance / 100.0)  # Cap boost at 0.3
                
                confidence_score = min(1.0, base_confidence + significance_boost)
                
                suggestions.append({
                    'scheme': mapping['scheme'],
                    'code': mapping['classification_code'],
                    'confidence_score': confidence_score,
                    'reasoning': f"Based on {feature['feature_count']} {feature_class} features",
                    'feature_analysis': feature
                })
        
        # Sort by confidence and remove duplicates
        suggestions.sort(key=lambda x: x['confidence_score'], reverse=True)
        
        # Remove duplicate classifications, keeping highest confidence
        seen_classifications = set()
        unique_suggestions = []
        
        for suggestion in suggestions:
            key = (suggestion['scheme'], suggestion['code'])
            if key not in seen_classifications:
                seen_classifications.add(key)
                unique_suggestions.append(suggestion)
        
        return unique_suggestions[:10]  # Limit to top 10 suggestions
    
    def _apply_classification(self, dataset, suggestion):
        """Apply a classification suggestion to a dataset"""
        
        try:
            classification = Classification.objects.get(
                scheme=suggestion['scheme'],
                code=suggestion['code']
            )
            
            dataset_classification, created = DatasetClassification.objects.get_or_create(
                dataset=dataset,
                classification=classification,
                defaults={
                    'confidence_score': suggestion['confidence_score'],
                    'auto_assigned': True
                }
            )
            
            if not created and dataset_classification.confidence_score < suggestion['confidence_score']:
                # Update if new confidence is higher
                dataset_classification.confidence_score = suggestion['confidence_score']
                dataset_classification.save()
            
            return dataset_classification, created
            
        except Classification.DoesNotExist:
            logger.warning(f"Classification not found: {suggestion['scheme']} - {suggestion['code']}")
            return None, False
    
    def _load_feature_mappings(self):
        """Load predefined mappings from geographic features to classifications"""
        
        # This could be loaded from a configuration file or database
        # For now, using inline definitions
        mappings = {
            'H': {  # Hydrographic features
                'LK': [  # Lakes
                    {'scheme': 'ISO_19115', 'classification_code': 'inlandWaters', 'base_confidence': 0.8},
                    {'scheme': 'INSPIRE', 'classification_code': 'HY', 'base_confidence': 0.85}
                ],
                'STM': [  # Streams
                    {'scheme': 'ISO_19115', 'classification_code': 'inlandWaters', 'base_confidence': 0.75},
                    {'scheme': 'INSPIRE', 'classification_code': 'HY', 'base_confidence': 0.8}
                ]
            },
            'T': {  # Transportation features
                'RD': [  # Roads
                    {'scheme': 'ISO_19115', 'classification_code': 'transportation', 'base_confidence': 0.9},
                    {'scheme': 'INSPIRE', 'classification_code': 'TN', 'base_confidence': 0.85}
                ],
                'RR': [  # Railways
                    {'scheme': 'ISO_19115', 'classification_code': 'transportation', 'base_confidence': 0.85},
                    {'scheme': 'INSPIRE', 'classification_code': 'TN', 'base_confidence': 0.8}
                ]
            },
            'L': {  # Land cover features
                'FRST': [  # Forests
                    {'scheme': 'ISO_19115', 'classification_code': 'environment', 'base_confidence': 0.8},
                    {'scheme': 'INSPIRE', 'classification_code': 'LC', 'base_confidence': 0.85}
                ]
            },
            'P': {  # Populated places
                'PPL': [  # Populated places
                    {'scheme': 'ISO_19115', 'classification_code': 'society', 'base_confidence': 0.7},
                    {'scheme': 'INSPIRE', 'classification_code': 'AU', 'base_confidence': 0.75}
                ]
            }
        }
        
        return mappings

    def batch_classify_datasets(self, dataset_queryset=None, batch_size=100):
        """Batch process auto-classification for multiple datasets"""
        
        if dataset_queryset is None:
            dataset_queryset = Dataset.objects.filter(
                coverage__isnull=False,
                coverage__geometry__isnull=False
            ).exclude(
                classifications__auto_assigned=True
            )
        
        total_datasets = dataset_queryset.count()
        processed = 0
        
        logger.info(f"Starting batch auto-classification for {total_datasets} datasets")
        
        for dataset in dataset_queryset.iterator(chunk_size=batch_size):
            try:
                classifications = self.classify_dataset(dataset.id)
                processed += 1
                
                if processed % batch_size == 0:
                    logger.info(f"Processed {processed}/{total_datasets} datasets")
                    
            except Exception as e:
                logger.error(f"Error classifying dataset {dataset.id}: {e}")
                
        logger.info(f"Completed batch auto-classification. Processed {processed} datasets")
```

### Search Performance Optimisation

#### 7.1 Query Optimisation
```python
# datasets/services/search_optimisation.py

class SearchQueryOptimiser:
    """Optimise search queries for the normalised schema"""
    
    def optimise_faceted_search_query(self, base_queryset, facet_params):
        """Optimise faceted search queries with proper indexing"""
        
        # Use select_related for 1:1 relationships
        queryset = base_queryset.select_related('coverage', 'usage')
        
        # Use prefetch_related for M:N relationships with filtering
        country_prefetch = Prefetch(
            'countries',
            queryset=DatasetCountry.objects.select_related('country')
        )
        
        classification_prefetch = Prefetch(
            'classifications',
            queryset=DatasetClassification.objects.select_related('classification')
        )
        
        queryset = queryset.prefetch_related(
            country_prefetch,
            classification_prefetch,
            'endpoints'
        )
        
        return queryset
    
    def build_search_index_hints(self, search_params):
        """Provide index hints for complex search queries"""
        
        hints = []
        
        # Spatial index hints
        if any(key in search_params for key in ['location', 'bbox', 'countries']):
            hints.append('USE INDEX (idx_coverage_geometry)')
        
        # Text search index hints
        if 'q' in search_params:
            hints.append('USE INDEX (idx_dataset_search_vector)')
        
        # Classification index hints
        if any(key in search_params for key in ['iso_codes', 'inspire_codes', 'themes']):
            hints.append('USE INDEX (idx_dataset_classification_class)')
        
        return hints


class SearchResultsRanking:
    """Advanced ranking algorithms for search results"""
    
    def calculate_relevance_score(self, dataset, search_params, feature_weights=None):
        """Calculate comprehensive relevance score"""
        
        if feature_weights is None:
            feature_weights = {
                'text_relevance': 0.3,
                'spatial_relevance': 0.25,
                'popularity': 0.2,
                'freshness': 0.15,
                'classification_match': 0.1
            }
        
        scores = {}
        
        # Text relevance (if text query provided)
        if 'q' in search_params and hasattr(dataset, 'text_rank'):
            scores['text_relevance'] = min(1.0, float(dataset.text_rank) / 1.0)
        else:
            scores['text_relevance'] = 0.0
        
        # Spatial relevance
        if hasattr(dataset, 'spatial_distance'):
            # Inverse distance scoring (closer = higher score)
            max_distance_km = 1000  # Normalisation factor
            distance_km = dataset.spatial_distance.km
            scores['spatial_relevance'] = max(0.0, 1.0 - (distance_km / max_distance_km))
        else:
            scores['spatial_relevance'] = 0.5  # Neutral score if no spatial component
        
        # Popularity score
        popularity = getattr(dataset.usage, 'popularity_score', 0) if hasattr(dataset, 'usage') else 0
        scores['popularity'] = min(1.0, popularity / 100.0)  # Assume max popularity is 100
        
        # Freshness score (more recent = higher score)
        days_since_creation = (timezone.now() - dataset.created_at).days
        max_age_days = 365 * 2  # 2 years for full decay
        scores['freshness'] = max(0.0, 1.0 - (days_since_creation / max_age_days))
        
        # Classification match score
        classification_score = self._calculate_classification_match_score(
            dataset, search_params
        )
        scores['classification_match'] = classification_score
        
        # Calculate weighted final score
        final_score = sum(
            scores[feature] * feature_weights[feature]
            for feature in feature_weights.keys()
        )
        
        return final_score, scores
    
    def _calculate_classification_match_score(self, dataset, search_params):
        """Calculate how well dataset classifications match search parameters"""
        
        if not hasattr(dataset, '_prefetched_classifications'):
            return 0.0
        
        requested_classifications = set()
        
        # Collect requested classification codes
        for param in ['iso_codes', 'inspire_codes', 'themes']:
            if param in search_params:
                requested_classifications.update(search_params[param])
        
        if not requested_classifications:
            return 0.0
        
        # Check matches
        dataset_classifications = set()
        total_confidence = 0
        match_count = 0
        
        for class_rel in dataset._prefetched_classifications:
            code = class_rel.classification.code
            dataset_classifications.add(code)
            
            if code in requested_classifications:
                confidence = class_rel.confidence_score or 1.0
                total_confidence += confidence
                match_count += 1
        
        if match_count == 0:
            return 0.0
        
        # Score based on match ratio and average confidence
        match_ratio = match_count / len(requested_classifications)
        avg_confidence = total_confidence / match_count
        
        return (match_ratio + avg_confidence) / 2.0
```

This comprehensive migration guide covers all phases of the database normalisation project with detailed implementation steps, validation procedures, and rollback plans. Each phase builds upon the previous ones to ensure a smooth transition from the legacy wide table structure to the optimised normalised schema.