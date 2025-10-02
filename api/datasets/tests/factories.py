"""
Test factories for normalized dataset models.

Provides factory classes for creating test data for all normalized
dataset models using factory_boy library.
"""

import factory
import factory.fuzzy
from django.contrib.gis.geos import Point, Polygon
from django.utils import timezone
from datetime import timedelta
import uuid

from core.models import DataSource
from datasets.models import (
    # Normalized schema models
    Dataset, Country, DatasetCoverage, DatasetEndpoint,
    DatasetCountry, Classification, DatasetClassification,
    DatasetUsage, DatasetMetadata, ProcessingLog,
    
    # Legacy and related models
    LegacyDataset, GlobalGazetteer, DatasetAsset,
    DatasetCollection, DatasetViewHistory
)


# Reference data factories
class CountryFactory(factory.django.DjangoModelFactory):
    """Factory for Country reference data."""
    
    class Meta:
        model = Country
        django_get_or_create = ('code',)
    
    code = factory.Sequence(lambda n: f'T{n:02d}')  # Test country codes
    alpha2 = factory.LazyAttribute(lambda obj: obj.code[:2])
    name = factory.Faker('country')
    continent = factory.fuzzy.FuzzyChoice(['EU', 'AS', 'AF', 'NA', 'SA', 'OC'])
    bbox = factory.LazyFunction(
        lambda: Polygon.from_bbox((-2.0, 50.0, 2.0, 54.0))  # UK-like bbox
    )


class DataSourceFactory(factory.django.DjangoModelFactory):
    """Factory for DataSource (from core app)."""
    
    class Meta:
        model = DataSource
        django_get_or_create = ('name',)
    
    name = factory.Faker('company')
    description = factory.Faker('text', max_nb_chars=200)
    url = factory.Faker('url')
    is_active = True


class GlobalGazetteerFactory(factory.django.DjangoModelFactory):
    """Factory for GlobalGazetteer entries."""
    
    class Meta:
        model = GlobalGazetteer
    
    name = factory.Faker('city')
    name_lower = factory.LazyAttribute(lambda obj: obj.name.lower())
    display_name = factory.LazyAttribute(lambda obj: f"{obj.name}, Test Region")
    place_type = factory.fuzzy.FuzzyChoice(['city', 'town', 'village', 'hamlet'])
    coordinates = factory.LazyFunction(
        lambda: Point(-1.0 + factory.Faker('pyfloat', min_value=-1, max_value=1).generate({}),
                     51.0 + factory.Faker('pyfloat', min_value=-1, max_value=1).generate({}))
    )
    importance = factory.fuzzy.FuzzyFloat(0.1, 1.0)
    population = factory.fuzzy.FuzzyInteger(1000, 1000000)
    country_code = factory.fuzzy.FuzzyChoice(['GB', 'US', 'FR', 'DE'])
    country_name = factory.Faker('country')
    feature_class = factory.fuzzy.FuzzyChoice(['P', 'A', 'H', 'T'])
    feature_code = factory.fuzzy.FuzzyChoice(['PPL', 'PPLA', 'ADM1', 'ADM2'])
    search_tier = factory.fuzzy.FuzzyChoice([1, 2, 3])
    is_active = True


# Core normalized model factories
class DatasetFactory(factory.django.DjangoModelFactory):
    """Factory for normalized Dataset model."""
    
    class Meta:
        model = Dataset
    
    title = factory.Faker('sentence', nb_words=4)
    description = factory.Faker('text', max_nb_chars=500)
    data_source = factory.SubFactory(DataSourceFactory)
    external_id = factory.Faker('uuid4')
    data_type = factory.fuzzy.FuzzyChoice(['raster', 'vector', 'tabular', 'point_cloud'])
    licensing = factory.fuzzy.FuzzyChoice(['open', 'commercial', 'restricted', 'academic'])
    temporal_start = factory.fuzzy.FuzzyDateTime(
        timezone.now() - timedelta(days=365), 
        timezone.now()
    )
    temporal_end = factory.LazyAttribute(
        lambda obj: obj.temporal_start + timedelta(days=30) if obj.temporal_start else None
    )
    coordinate_system = factory.fuzzy.FuzzyChoice(['EPSG:4326', 'EPSG:3857', 'EPSG:27700'])
    resolution = factory.fuzzy.FuzzyChoice(['30m', '10m', '1:50000', 'N/A'])
    quality_completeness = factory.fuzzy.FuzzyFloat(0.7, 1.0)
    quality_accuracy = factory.fuzzy.FuzzyFloat(0.7, 1.0)
    quality_currentness = factory.fuzzy.FuzzyFloat(0.7, 1.0)
    is_active = True
    is_public = True
    primary_location = factory.SubFactory(GlobalGazetteerFactory)
    nearest_city = factory.SubFactory(GlobalGazetteerFactory)


class DatasetCoverageFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetCoverage."""
    
    class Meta:
        model = DatasetCoverage
    
    dataset = factory.SubFactory(DatasetFactory)
    geometry = factory.LazyFunction(
        lambda: Polygon.from_bbox((-1.5, 50.5, -0.5, 51.5))  # Central London area
    )
    bbox = factory.LazyAttribute(lambda obj: obj.geometry.envelope)
    area_sqkm = factory.fuzzy.FuzzyFloat(100.0, 10000.0)


class DatasetEndpointFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetEndpoint."""
    
    class Meta:
        model = DatasetEndpoint
    
    dataset = factory.SubFactory(DatasetFactory)
    method = factory.fuzzy.FuzzyChoice(['wms', 'wfs', 'api', 'download', 'ogcapi'])
    url = factory.Faker('url')
    layer_name = factory.Faker('slug')
    formats_available = factory.LazyFunction(
        lambda: factory.Faker('random_elements', 
                            elements=['GeoTIFF', 'Shapefile', 'GeoJSON', 'CSV'],
                            length=2, unique=True).generate({})
    )
    is_primary = False


class DatasetUsageFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetUsage."""
    
    class Meta:
        model = DatasetUsage
    
    dataset = factory.SubFactory(DatasetFactory)
    view_count = factory.fuzzy.FuzzyInteger(0, 10000)
    download_count = factory.fuzzy.FuzzyInteger(0, 1000)
    api_call_count = factory.fuzzy.FuzzyInteger(0, 50000)
    last_accessed = factory.fuzzy.FuzzyDateTime(
        timezone.now() - timedelta(days=30),
        timezone.now()
    )
    daily_stats = factory.LazyFunction(dict)


class DatasetMetadataFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetMetadata."""
    
    class Meta:
        model = DatasetMetadata
    
    dataset = factory.SubFactory(DatasetFactory)
    ogc_metadata = factory.LazyFunction(
        lambda: {
            'title': factory.Faker('sentence').generate({}),
            'abstract': factory.Faker('text', max_nb_chars=200).generate({}),
            'keywords': factory.Faker('words', nb=5).generate({})
        }
    )
    source_payload = factory.LazyFunction(
        lambda: {
            'id': str(uuid.uuid4()),
            'harvested_at': timezone.now().isoformat()
        }
    )
    lineage = factory.LazyFunction(
        lambda: {
            'processing_steps': ['import', 'validation', 'publish'],
            'source_systems': ['external_api']
        }
    )
    processing_level = factory.fuzzy.FuzzyChoice(['L0', 'L1A', 'L1B', 'L2', 'L3'])
    platform = factory.fuzzy.FuzzyChoice(['satellite', 'aircraft', 'ground', 'sensor'])
    instruments = factory.LazyFunction(
        lambda: factory.Faker('random_elements',
                            elements=['MODIS', 'Landsat', 'GPS', 'Lidar'],
                            length=2, unique=True).generate({})
    )
    contact_info = factory.LazyFunction(
        lambda: {
            'name': factory.Faker('name').generate({}),
            'email': factory.Faker('email').generate({}),
            'organisation': factory.Faker('company').generate({})
        }
    )
    custom_fields = factory.LazyFunction(dict)


class ClassificationFactory(factory.django.DjangoModelFactory):
    """Factory for Classification taxonomy."""
    
    class Meta:
        model = Classification
        django_get_or_create = ('scheme', 'code')
    
    code = factory.Faker('slug')
    label = factory.Faker('sentence', nb_words=3)
    scheme = factory.fuzzy.FuzzyChoice(['iso19115', 'inspire', 'theme', 'tag', 'domain'])
    description = factory.Faker('text', max_nb_chars=200)
    is_active = True


class DatasetClassificationFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetClassification."""
    
    class Meta:
        model = DatasetClassification
    
    dataset = factory.SubFactory(DatasetFactory)
    classification = factory.SubFactory(ClassificationFactory)
    confidence = factory.fuzzy.FuzzyFloat(0.5, 1.0)
    is_primary = False


class DatasetCountryFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetCountry."""
    
    class Meta:
        model = DatasetCountry
    
    dataset = factory.SubFactory(DatasetFactory)
    country = factory.SubFactory(CountryFactory)
    coverage_percent = factory.fuzzy.FuzzyFloat(1.0, 100.0)


class ProcessingLogFactory(factory.django.DjangoModelFactory):
    """Factory for ProcessingLog."""
    
    class Meta:
        model = ProcessingLog
    
    operation = factory.fuzzy.FuzzyChoice([
        'dataset_harvest', 'country_detection', 'quality_assessment',
        'gazetteer_integration', 'search_indexing'
    ])
    dataset = factory.SubFactory(DatasetFactory)
    message = factory.Faker('sentence', nb_words=10)


# Legacy and related model factories
class LegacyDatasetFactory(factory.django.DjangoModelFactory):
    """Factory for legacy Dataset model."""
    
    class Meta:
        model = LegacyDataset
    
    title = factory.Faker('sentence', nb_words=4)
    description = factory.Faker('text', max_nb_chars=500)
    data_source = factory.SubFactory(DataSourceFactory)
    external_id = factory.Faker('uuid4')
    data_type = factory.fuzzy.FuzzyChoice(['raster', 'vector', 'tabular'])
    licensing = factory.fuzzy.FuzzyChoice(['open', 'commercial', 'restricted'])
    bbox_north = factory.fuzzy.FuzzyFloat(50.0, 60.0)
    bbox_south = factory.fuzzy.FuzzyFloat(49.0, 59.0)
    bbox_east = factory.fuzzy.FuzzyFloat(-1.0, 2.0)
    bbox_west = factory.fuzzy.FuzzyFloat(-2.0, 1.0)
    geometry = factory.LazyAttribute(
        lambda obj: Polygon.from_bbox((obj.bbox_west, obj.bbox_south, obj.bbox_east, obj.bbox_north))
        if all(x is not None for x in [obj.bbox_west, obj.bbox_south, obj.bbox_east, obj.bbox_north])
        else None
    )
    is_active = True
    is_public = True


class DatasetAssetFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetAsset."""
    
    class Meta:
        model = DatasetAsset
    
    dataset = factory.SubFactory(DatasetFactory)
    key = factory.fuzzy.FuzzyChoice(['data', 'thumbnail', 'metadata', 'preview'])
    title = factory.Faker('sentence', nb_words=3)
    description = factory.Faker('text', max_nb_chars=100)
    href = factory.Faker('url')
    media_type = factory.fuzzy.FuzzyChoice([
        'application/geo+json', 'image/png', 'application/xml', 'text/csv'
    ])
    file_size = factory.fuzzy.FuzzyInteger(1024, 10485760)  # 1KB to 10MB


class DatasetCollectionFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetCollection."""
    
    class Meta:
        model = DatasetCollection
    
    name = factory.Faker('sentence', nb_words=3)
    description = factory.Faker('text', max_nb_chars=300)
    
    @factory.post_generation
    def datasets(self, create, extracted, **kwargs):
        if not create:
            return
        
        if extracted:
            for dataset in extracted:
                self.datasets.add(dataset)
        else:
            # Add 2-5 random datasets
            datasets = DatasetFactory.create_batch(
                factory.fuzzy.FuzzyInteger(2, 5).fuzz()
            )
            for dataset in datasets:
                self.datasets.add(dataset)


class DatasetViewHistoryFactory(factory.django.DjangoModelFactory):
    """Factory for DatasetViewHistory."""
    
    class Meta:
        model = DatasetViewHistory
    
    dataset = factory.SubFactory(DatasetFactory)
    date = factory.fuzzy.FuzzyDate(
        timezone.now().date() - timedelta(days=30),
        timezone.now().date()
    )
    view_count = factory.fuzzy.FuzzyInteger(1, 500)
    unique_viewers = factory.LazyAttribute(
        lambda obj: min(obj.view_count, factory.fuzzy.FuzzyInteger(1, obj.view_count).fuzz())
    )


# Factory traits and helper methods
class DatasetWithRelatedFactory(DatasetFactory):
    """Factory that creates a complete dataset with all related data."""
    
    @factory.post_generation
    def create_related(self, create, extracted, **kwargs):
        if not create:
            return
        
        # Create coverage
        DatasetCoverageFactory(dataset=self)
        
        # Create endpoints
        DatasetEndpointFactory.create_batch(2, dataset=self)
        DatasetEndpointFactory(dataset=self, is_primary=True)
        
        # Create usage stats
        DatasetUsageFactory(dataset=self)
        
        # Create metadata
        DatasetMetadataFactory(dataset=self)
        
        # Create country coverage
        countries = CountryFactory.create_batch(2)
        for country in countries:
            DatasetCountryFactory(dataset=self, country=country)
        
        # Create classifications
        classifications = ClassificationFactory.create_batch(3)
        for i, classification in enumerate(classifications):
            DatasetClassificationFactory(
                dataset=self, 
                classification=classification,
                is_primary=(i == 0)
            )


# Helper functions for common test scenarios
def create_test_dataset_with_coverage():
    """Create a dataset with spatial coverage for spatial queries."""
    dataset = DatasetFactory()
    DatasetCoverageFactory(
        dataset=dataset,
        geometry=Polygon.from_bbox((-1.0, 51.0, 0.0, 52.0)),  # London area
        area_sqkm=1000.0
    )
    return dataset


def create_test_dataset_with_endpoints():
    """Create a dataset with multiple access endpoints."""
    dataset = DatasetFactory()
    
    # Primary endpoint
    DatasetEndpointFactory(
        dataset=dataset,
        method='api',
        is_primary=True,
        formats_available=['GeoJSON', 'CSV']
    )
    
    # Secondary endpoints
    DatasetEndpointFactory(
        dataset=dataset,
        method='wms',
        formats_available=['PNG', 'JPEG']
    )
    
    DatasetEndpointFactory(
        dataset=dataset,
        method='download',
        formats_available=['Shapefile', 'GeoTIFF']
    )
    
    return dataset


def create_test_dataset_with_usage_stats():
    """Create a dataset with realistic usage statistics."""
    dataset = DatasetFactory()
    
    # Usage stats
    DatasetUsageFactory(
        dataset=dataset,
        view_count=1000,
        download_count=50,
        api_call_count=5000
    )
    
    # View history
    for i in range(30):  # 30 days of history
        DatasetViewHistoryFactory(
            dataset=dataset,
            date=timezone.now().date() - timedelta(days=i),
            view_count=factory.fuzzy.FuzzyInteger(10, 100).fuzz()
        )
    
    return dataset


def create_test_country_with_datasets():
    """Create a country with multiple datasets covering it."""
    country = CountryFactory()
    datasets = DatasetFactory.create_batch(5)
    
    for dataset in datasets:
        DatasetCountryFactory(
            dataset=dataset,
            country=country,
            coverage_percent=factory.fuzzy.FuzzyFloat(10.0, 90.0).fuzz()
        )
    
    return country, datasets