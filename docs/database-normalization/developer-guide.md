# Developer Guide for Normalised Database Schema

## Quick Start

This guide helps developers work effectively with the normalised database schema, providing practical examples, best practices, and common patterns for accessing and manipulating data.

### Key Changes for Developers

✅ **Backward Compatibility**: Existing code continues to work via property methods
🚀 **Performance**: Significantly faster queries with proper relationship usage  
🆕 **New Capabilities**: Rich relationship data and advanced filtering options
⚠️ **Best Practice**: Use optimised querysets to avoid N+1 query problems

## Working with Models

### Basic Model Usage

```python
from datasets.models import Dataset, DatasetCoverage, DatasetCountry

# Create a new dataset with relationships
dataset = Dataset.objects.create(
    title="UK Transport Networks",
    description="Comprehensive transport infrastructure data",
    provider="UK_GOV",
    source_id="transport_001"
)

# Add spatial coverage
coverage = DatasetCoverage.objects.create(
    dataset=dataset,
    geometry=polygon_geometry,  # Your geometry object
    area_km2=242495.0  # UK area
)

# Add country relationship with coverage percentage
uk_country = Country.objects.get(alpha_3='GBR')
DatasetCountry.objects.create(
    dataset=dataset,
    country=uk_country,
    coverage_percentage=100.0,
    auto_detected=False
)
```

### Accessing Related Data Efficiently

#### ❌ Inefficient (causes N+1 queries)
```python
# This triggers a database query for each dataset
datasets = Dataset.objects.all()
for dataset in datasets:
    print(dataset.countries_covered)  # Database query per iteration
    print(dataset.view_count)         # Another query per iteration
```

#### ✅ Efficient (single optimised query)
```python
# This uses prefetching to load all data in optimal queries
datasets = Dataset.objects.with_full_data()  # Custom manager method
for dataset in datasets:
    print(dataset.countries_covered)  # Uses prefetched data
    print(dataset.view_count)         # Uses prefetched data
```

### Custom Manager Methods

The normalised models include optimised manager methods:

```python
# Get datasets with minimal related data (for lists)
datasets = Dataset.objects.with_search_data()

# Get datasets with complete related data (for detail views)  
dataset = Dataset.objects.with_full_data().get(id=dataset_id)

# Get active datasets only
active_datasets = Dataset.objects.active()

# Chain manager methods
recent_uk_datasets = Dataset.objects.active().with_search_data().filter(
    countries__country__alpha_3='GBR',
    created_at__gte=timezone.now() - timedelta(days=30)
)
```

## Querying Patterns

### Country-Based Filtering

```python
# Find datasets covering specific countries
uk_datasets = Dataset.objects.filter(
    countries__country__alpha_3='GBR'
).distinct()

# Filter by minimum coverage percentage
significant_uk_coverage = Dataset.objects.filter(
    countries__country__alpha_3='GBR',
    countries__coverage_percentage__gte=50.0
).distinct()

# Multiple countries with OR logic
eu_datasets = Dataset.objects.filter(
    countries__country__alpha_3__in=['GBR', 'DEU', 'FRA', 'ESP']
).distinct()

# Multiple countries with AND logic (datasets covering ALL specified countries)
multi_country_datasets = Dataset.objects.annotate(
    country_count=Count('countries', filter=Q(
        countries__country__alpha_3__in=['GBR', 'DEU', 'FRA']
    ))
).filter(country_count=3)  # Covers all 3 countries
```

### Classification-Based Filtering

```python
# Filter by classification scheme and code
transport_datasets = Dataset.objects.filter(
    classifications__classification__scheme='ISO_19115',
    classifications__classification__code='transportation'
).distinct()

# Filter by multiple classifications (OR logic)
env_or_transport = Dataset.objects.filter(
    Q(classifications__classification__code='environment') |
    Q(classifications__classification__code='transportation')
).distinct()

# Filter by confidence score
high_confidence_classifications = Dataset.objects.filter(
    classifications__confidence_score__gte=0.8
).distinct()

# Only auto-assigned classifications
auto_classified = Dataset.objects.filter(
    classifications__auto_assigned=True
).distinct()
```

### Spatial Queries

```python
# Point intersection
london_point = Point(-0.1276, 51.5074, srid=4326)
london_datasets = Dataset.objects.filter(
    coverage__geometry__contains=london_point
)

# Bounding box intersection
bbox = Polygon.from_bbox([-1.0, 51.0, 0.0, 52.0])  # London area
bbox_datasets = Dataset.objects.filter(
    coverage__geometry__intersects=bbox
)

# Distance-based queries
nearby_datasets = Dataset.objects.filter(
    coverage__centroid__distance_lte=(london_point, D(km=50))
).annotate(
    distance=Distance('coverage__centroid', london_point)
).order_by('distance')

# Area-based filtering
large_datasets = Dataset.objects.filter(
    coverage__area_km2__gte=10000  # >= 10,000 km²
)
```

### Advanced Querying with Annotations

```python
# Annotate with related data counts
datasets_with_counts = Dataset.objects.annotate(
    country_count=Count('countries', distinct=True),
    classification_count=Count('classifications', distinct=True),
    endpoint_count=Count('endpoints', distinct=True)
).filter(country_count__gte=3)  # Datasets covering 3+ countries

# Annotate with computed values
popular_datasets = Dataset.objects.annotate(
    total_usage=F('usage__view_count') + F('usage__download_count'),
    avg_coverage=Avg('countries__coverage_percentage')
).filter(total_usage__gte=100).order_by('-total_usage')

# Complex annotations with CASE statements
categorised_datasets = Dataset.objects.annotate(
    size_category=Case(
        When(coverage__area_km2__lt=1000, then=Value('Local')),
        When(coverage__area_km2__lt=100000, then=Value('Regional')),
        When(coverage__area_km2__lt=1000000, then=Value('National')),
        default=Value('International'),
        output_field=CharField()
    )
)
```

## Working with Relationships

### Creating Complex Relationships

```python
def create_dataset_with_relationships(dataset_data, relationships_data):
    """Create a dataset with all relationships in a transaction"""
    
    with transaction.atomic():
        # Create core dataset
        dataset = Dataset.objects.create(**dataset_data)
        
        # Add spatial coverage
        if 'coverage' in relationships_data:
            DatasetCoverage.objects.create(
                dataset=dataset,
                **relationships_data['coverage']
            )
        
        # Add country relationships
        for country_data in relationships_data.get('countries', []):
            country = Country.objects.get(alpha_3=country_data['alpha_3'])
            DatasetCountry.objects.create(
                dataset=dataset,
                country=country,
                coverage_percentage=country_data.get('coverage_percentage', 100.0)
            )
        
        # Add classifications
        for class_data in relationships_data.get('classifications', []):
            classification = Classification.objects.get(
                scheme=class_data['scheme'],
                code=class_data['code']
            )
            DatasetClassification.objects.create(
                dataset=dataset,
                classification=classification,
                confidence_score=class_data.get('confidence_score', 1.0)
            )
        
        # Add endpoints
        for endpoint_data in relationships_data.get('endpoints', []):
            DatasetEndpoint.objects.create(
                dataset=dataset,
                **endpoint_data
            )
    
    return dataset
```

### Updating Relationships

```python
def update_dataset_countries(dataset_id, new_countries):
    """Update country relationships for a dataset"""
    
    dataset = Dataset.objects.get(id=dataset_id)
    
    with transaction.atomic():
        # Get existing countries
        existing_countries = set(
            dataset.countries.values_list('country__alpha_3', flat=True)
        )
        new_country_codes = set(c['alpha_3'] for c in new_countries)
        
        # Remove countries no longer present
        to_remove = existing_countries - new_country_codes
        if to_remove:
            DatasetCountry.objects.filter(
                dataset=dataset,
                country__alpha_3__in=to_remove
            ).delete()
        
        # Add or update countries
        for country_data in new_countries:
            country = Country.objects.get(alpha_3=country_data['alpha_3'])
            DatasetCountry.objects.update_or_create(
                dataset=dataset,
                country=country,
                defaults={
                    'coverage_percentage': country_data.get('coverage_percentage', 100.0),
                    'auto_detected': country_data.get('auto_detected', False)
                }
            )
```

## Testing with Normalised Models

### Test Factories

```python
# tests/factories.py
import factory
from datasets.models import Dataset, Country, Classification

class CountryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Country
    
    alpha_3 = factory.Sequence(lambda n: f'C{n:02d}')
    name = factory.Faker('country')
    is_active = True

class ClassificationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Classification
    
    scheme = factory.Iterator(['ISO_19115', 'INSPIRE', 'THEME'])
    code = factory.Sequence(lambda n: f'code_{n}')
    label = factory.Faker('word')

class DatasetFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Dataset
    
    title = factory.Faker('sentence', nb_words=4)
    description = factory.Faker('paragraph')
    provider = factory.Faker('company')
    source_id = factory.Sequence(lambda n: f'dataset_{n}')

    @factory.post_generation
    def countries(self, create, extracted, **kwargs):
        if not create:
            return
        
        if extracted:
            for country_data in extracted:
                if isinstance(country_data, str):
                    country = Country.objects.get(alpha_3=country_data)
                    DatasetCountry.objects.create(dataset=self, country=country)
                else:
                    country = Country.objects.get(alpha_3=country_data['alpha_3'])
                    DatasetCountry.objects.create(
                        dataset=self,
                        country=country,
                        **{k: v for k, v in country_data.items() if k != 'alpha_3'}
                    )
```

### Test Examples

```python
# tests/test_normalised_models.py
from django.test import TestCase, TransactionTestCase
from django.db import transaction
from .factories import DatasetFactory, CountryFactory

class TestNormalisedQueries(TestCase):
    def setUp(self):
        self.countries = CountryFactory.create_batch(3)
        self.datasets = DatasetFactory.create_batch(
            5, 
            countries=[c.alpha_3 for c in self.countries[:2]]  # Each dataset covers first 2 countries
        )
    
    def test_efficient_country_filtering(self):
        """Test that country filtering uses efficient queries"""
        
        # This should use only 2-3 queries with proper prefetching
        with self.assertMaxQueries(3):
            datasets = Dataset.objects.filter(
                countries__country__alpha_3=self.countries[0].alpha_3
            ).select_related('usage').prefetch_related('countries__country')
            
            # Access related data (should not trigger additional queries)
            for dataset in datasets:
                _ = dataset.countries_covered
                _ = dataset.view_count
    
    def test_complex_query_performance(self):
        """Test performance of complex queries"""
        
        with self.assertMaxQueries(5):  # Should be efficient even with complex filters
            results = Dataset.objects.annotate(
                country_count=Count('countries'),
                avg_coverage=Avg('countries__coverage_percentage')
            ).filter(
                country_count__gte=2,
                avg_coverage__gte=50.0
            ).select_related('usage')
            
            self.assertTrue(len(list(results)) > 0)
    
    def test_relationship_integrity(self):
        """Test that relationship integrity is maintained"""
        
        dataset = self.datasets[0]
        original_country_count = dataset.countries.count()
        
        # Delete a country relationship
        dataset.countries.first().delete()
        
        # Verify count decreased
        self.assertEqual(
            dataset.countries.count(), 
            original_country_count - 1
        )
        
        # Verify dataset still exists
        self.assertTrue(Dataset.objects.filter(id=dataset.id).exists())
```

### Performance Testing

```python
def test_query_performance_regression():
    """Test that queries meet performance expectations"""
    
    # Create test data
    datasets = DatasetFactory.create_batch(100)
    
    import time
    
    # Test country filtering performance
    start_time = time.time()
    results = list(Dataset.objects.filter(
        countries__country__alpha_3='GBR'
    ).select_related('usage')[:50])
    duration = time.time() - start_time
    
    # Should complete in <100ms for 50 results
    assert duration < 0.1, f"Query too slow: {duration:.3f}s"
    assert len(results) <= 50
```

## API Development Patterns

### Serializer Best Practices

```python
class OptimisedDatasetSerializer(serializers.ModelSerializer):
    """Serializer optimised for normalised schema"""
    
    countries_covered = serializers.SerializerMethodField()
    primary_classification = serializers.SerializerMethodField()
    
    def get_countries_covered(self, obj):
        """Use prefetched data to avoid N+1 queries"""
        if hasattr(obj, '_prefetched_countries'):
            return [rel.country.alpha_3 for rel in obj._prefetched_countries]
        # Fallback for non-optimised querysets
        return list(obj.countries.values_list('country__alpha_3', flat=True))
    
    def get_primary_classification(self, obj):
        """Get highest confidence classification"""
        if hasattr(obj, '_prefetched_classifications'):
            classifications = obj._prefetched_classifications
            if classifications:
                best_classification = max(
                    classifications, 
                    key=lambda c: c.confidence_score or 0
                )
                return {
                    'scheme': best_classification.classification.scheme,
                    'code': best_classification.classification.code,
                    'confidence': best_classification.confidence_score
                }
        return None

# Use in views with proper prefetching
class DatasetViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        return Dataset.objects.with_full_data()  # Ensures optimal prefetching
    
    serializer_class = OptimisedDatasetSerializer
```

### Custom API Endpoints

```python
@api_view(['GET'])
def dataset_statistics(request):
    """API endpoint providing dataset statistics using efficient aggregation"""
    
    stats = Dataset.objects.aggregate(
        total_datasets=Count('id'),
        total_countries=Count('countries__country', distinct=True),
        total_area_km2=Sum('coverage__area_km2'),
        avg_classifications=Avg(
            Count('classifications', distinct=True)
        )
    )
    
    # Country distribution
    country_stats = Dataset.objects.values(
        'countries__country__alpha_3',
        'countries__country__name'
    ).annotate(
        dataset_count=Count('id', distinct=True),
        avg_coverage=Avg('countries__coverage_percentage')
    ).order_by('-dataset_count')[:10]
    
    return Response({
        'overview': stats,
        'top_countries': country_stats
    })
```

## Migration and Compatibility

### Backwards Compatibility Properties

The normalised models maintain backwards compatibility through property methods:

```python
# These properties work exactly as before normalisation
dataset = Dataset.objects.get(id=some_id)

# Legacy array-style access still works
countries = dataset.countries_covered  # Returns ['GBR', 'USA', 'DEU']
view_count = dataset.view_count        # Returns integer
geometry = dataset.geometry            # Returns geometry object

# But you can also access rich relationship data
country_details = [
    {
        'code': rel.country.alpha_3,
        'name': rel.country.name,
        'coverage_pct': rel.coverage_percentage
    }
    for rel in dataset.countries.select_related('country')
]
```

### Migrating Existing Code

#### Simple Property Access (No Changes Required)
```python
# This code requires no changes and continues to work
for dataset in Dataset.objects.all():
    if 'GBR' in dataset.countries_covered:
        print(f"UK dataset: {dataset.title}")
        print(f"Views: {dataset.view_count}")
```

#### Optimised Code (Recommended Updates)
```python
# Update to use optimised querysets for better performance
for dataset in Dataset.objects.with_search_data():  # ← Add optimised queryset
    if 'GBR' in dataset.countries_covered:
        print(f"UK dataset: {dataset.title}")
        print(f"Views: {dataset.view_count}")
        
        # Access new rich data available
        coverage_info = dataset.countries.filter(country__alpha_3='GBR').first()
        if coverage_info:
            print(f"UK coverage: {coverage_info.coverage_percentage}%")
```

## Common Mistakes to Avoid

### ❌ N+1 Query Problems
```python
# BAD: Triggers database query per dataset
datasets = Dataset.objects.all()  # Only fetches datasets
for dataset in datasets:
    print(dataset.countries_covered)  # Query for each dataset
```

### ✅ Efficient Prefetching
```python
# GOOD: Single optimised query set
datasets = Dataset.objects.prefetch_related('countries__country')
for dataset in datasets:
    print(dataset.countries_covered)  # Uses prefetched data
```

### ❌ Inefficient Filtering
```python
# BAD: Loads all datasets then filters in Python
all_datasets = Dataset.objects.all()
uk_datasets = [d for d in all_datasets if 'GBR' in d.countries_covered]
```

### ✅ Database-Level Filtering
```python
# GOOD: Filters at database level
uk_datasets = Dataset.objects.filter(countries__country__alpha_3='GBR')
```

This developer guide provides the essential patterns and best practices for working effectively with the normalised database schema while maintaining optimal performance.