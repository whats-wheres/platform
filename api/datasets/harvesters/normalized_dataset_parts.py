from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from decimal import Decimal
from datetime import datetime
from django.contrib.gis.geos import GEOSGeometry


@dataclass
class DatasetCoreData:
    """Core dataset information for the main Dataset table."""
    title: str
    description: Optional[str] = None
    data_source: Optional[str] = None
    external_id: Optional[str] = None
    data_type: Optional[str] = None
    vector_type: Optional[str] = None
    licensing: Optional[str] = None
    pricing: Optional[str] = None
    access_requirements: Optional[str] = None
    temporal_start: Optional[datetime] = None
    temporal_end: Optional[datetime] = None
    coordinate_system: Optional[str] = None
    resolution: Optional[str] = None
    quality_completeness: Optional[Decimal] = None
    quality_accuracy: Optional[Decimal] = None
    quality_currentness: Optional[Decimal] = None
    is_active: bool = True
    is_public: bool = True


@dataclass
class DatasetCoverageData:
    """Spatial coverage information for the DatasetCoverage table."""
    geometry: Optional[GEOSGeometry] = None
    bbox: Optional[GEOSGeometry] = None  # Auto-generated from geometry
    area_sqkm: Optional[Decimal] = None  # Calculated from geometry


@dataclass
class DatasetEndpointData:
    """Access endpoint information for the DatasetEndpoint table."""
    method: str  # 'download', 'api', 'wms', 'wfs', 'wcs', etc.
    url: str
    layer_name: Optional[str] = None
    formats_available: List[str] = None
    is_primary: bool = False
    
    def __post_init__(self):
        if self.formats_available is None:
            self.formats_available = []


@dataclass
class DatasetCountryData:
    """Country relationship information for the DatasetCountry table."""
    country_code: str  # ISO alpha-3 code
    coverage_percent: Optional[Decimal] = None


@dataclass
class DatasetClassificationData:
    """Classification relationship information for the DatasetClassification table."""
    scheme: str  # 'iso_19115', 'inspire', 'themes', 'keywords', etc.
    code: str
    label: str
    confidence: Optional[Decimal] = None
    is_primary: bool = False


@dataclass
class DatasetUsageData:
    """Usage statistics for the DatasetUsage table."""
    view_count: int = 0
    download_count: int = 0
    api_call_count: int = 0


@dataclass
class DatasetMetadataData:
    """Provider-specific metadata for the DatasetMetadata table."""
    ogc_metadata: Optional[Dict[str, Any]] = None
    source_payload: Optional[Dict[str, Any]] = None
    lineage: Optional[str] = None
    processing_level: Optional[str] = None
    platform: Optional[str] = None
    instruments: List[str] = None
    contact_info: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.instruments is None:
            self.instruments = []
        if self.ogc_metadata is None:
            self.ogc_metadata = {}
        if self.source_payload is None:
            self.source_payload = {}
        if self.contact_info is None:
            self.contact_info = {}


@dataclass
class HarvestedDatasetParts:
    """Container for all normalized dataset components."""
    core_dataset: DatasetCoreData
    coverage: Optional[DatasetCoverageData] = None
    endpoints: List[DatasetEndpointData] = None
    countries: List[DatasetCountryData] = None
    classifications: List[DatasetClassificationData] = None
    usage: Optional[DatasetUsageData] = None
    metadata: Optional[DatasetMetadataData] = None
    
    def __post_init__(self):
        if self.endpoints is None:
            self.endpoints = []
        if self.countries is None:
            self.countries = []
        if self.classifications is None:
            self.classifications = []
        if self.usage is None:
            self.usage = DatasetUsageData()
        if self.metadata is None:
            self.metadata = DatasetMetadataData()