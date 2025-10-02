"""
Modular harvesting framework for geospatial metadata discovery

This package provides a standardized framework for integrating with various
geospatial data sources and APIs to harvest metadata for the platform.

Available harvesters:
- OSHarvester: Ordnance Survey Data Hub (UK official mapping)
- CMRHarvester: NASA Common Metadata Repository (Earth observation data covering UK)
- USGSHarvester: USGS global datasets (covering UK)  
- OSMHarvester: OpenStreetMap UK data (crowd-sourced mapping)

All harvesters are restricted to datasets covering the United Kingdom only.

Usage:
    from datasets.harvesters import OSHarvester, CMRHarvester, USGSHarvester, OSMHarvester
    
    # Harvest from all sources
    harvesters = [
        OSHarvester(),
        CMRHarvester(),
        USGSHarvester(),
        OSMHarvester()
    ]
    
    for harvester in harvesters:
        count = harvester.harvest_datasets()
        print(f"Harvested {count} datasets from {harvester.source_name}")
"""

from .base_harvester import BaseHarvester
from .os_harvester import OSHarvester
from .cmr_harvester import CMRHarvester
from .usgs_harvester import USGSHarvester
from .osm_harvester import OSMHarvester

__all__ = [
    'BaseHarvester',
    'OSHarvester', 
    'CMRHarvester',
    'USGSHarvester',
    'OSMHarvester'
]