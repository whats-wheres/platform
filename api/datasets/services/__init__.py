"""
Datasets Services Package

Contains service layer components that provide unified interfaces
for complex operations across multiple models and external systems.

Services:
- HarvestService: Unified harvest operations interface
- GlobalCountryDetectionService: Country detection and mapping
- CSWDiscoveryEngine: CSW endpoint discovery and validation service
- DiscoveryScheduler: Automated CSW discovery scheduling service
"""

# Avoid imports at package level to prevent circular imports
# Import services explicitly when needed
