from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from datetime import datetime
from datasets.models import Dataset


class OGCLandingPageView(APIView):
    """
    OGC API - Common: Landing page endpoint
    Provides basic information about the API and available endpoints
    """
    
    def get(self, request):
        """Return OGC-compliant landing page"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        return Response({
            "title": "GIS Data Platform - OGC API",
            "description": "OGC API compliant interface for UK geospatial data discovery and access",
            "links": [
                {
                    "href": base_url,
                    "rel": "self",
                    "type": "application/json",
                    "title": "This document"
                },
                {
                    "href": f"{base_url}api",
                    "rel": "service-desc",
                    "type": "application/vnd.oai.openapi+json;version=3.0",
                    "title": "OpenAPI specification"
                },
                {
                    "href": f"{base_url}conformance",
                    "rel": "conformance",
                    "type": "application/json",
                    "title": "Conformance classes"
                },
                {
                    "href": f"{base_url}collections",
                    "rel": "data",
                    "type": "application/json",
                    "title": "Collections"
                }
            ],
            "contact": {
                "name": "GIS Data Platform",
                "url": request.build_absolute_uri('/')
            }
        }, status=status.HTTP_200_OK)


class OGCAPIDefinitionView(APIView):
    """
    OGC API - Common: API definition endpoint
    Returns OpenAPI 3.0 specification for the API
    """
    
    def get(self, request):
        """Return OpenAPI specification"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        openapi_spec = {
            "openapi": "3.0.3",
            "info": {
                "title": "GIS Data Platform - OGC API",
                "version": "1.0.0",
                "description": "OGC API compliant interface for UK geospatial data discovery and access",
                "contact": {
                    "name": "GIS Data Platform",
                    "url": request.build_absolute_uri('/')
                },
                "license": {
                    "name": "MIT",
                    "url": "https://opensource.org/licenses/MIT"
                }
            },
            "servers": [
                {
                    "url": base_url,
                    "description": "Production server"
                }
            ],
            "paths": {
                "/": {
                    "get": {
                        "summary": "Landing page",
                        "description": "Returns the landing page with links to API endpoints",
                        "responses": {
                            "200": {
                                "description": "Landing page",
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "$ref": "#/components/schemas/LandingPage"
                                        }
                                    }
                                }
                            }
                        }
                    }
                },
                "/conformance": {
                    "get": {
                        "summary": "Conformance classes",
                        "description": "Returns the conformance classes implemented by this API",
                        "responses": {
                            "200": {
                                "description": "Conformance classes",
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "$ref": "#/components/schemas/Conformance"
                                        }
                                    }
                                }
                            }
                        }
                    }
                },
                "/collections": {
                    "get": {
                        "summary": "Feature collections",
                        "description": "Returns available feature collections",
                        "responses": {
                            "200": {
                                "description": "Feature collections",
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "$ref": "#/components/schemas/Collections"
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "components": {
                "schemas": {
                    "LandingPage": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "links": {
                                "type": "array",
                                "items": {"$ref": "#/components/schemas/Link"}
                            }
                        }
                    },
                    "Link": {
                        "type": "object",
                        "properties": {
                            "href": {"type": "string", "format": "uri"},
                            "rel": {"type": "string"},
                            "type": {"type": "string"},
                            "title": {"type": "string"}
                        }
                    },
                    "Conformance": {
                        "type": "object",
                        "properties": {
                            "conformsTo": {
                                "type": "array",
                                "items": {"type": "string", "format": "uri"}
                            }
                        }
                    },
                    "Collections": {
                        "type": "object",
                        "properties": {
                            "links": {
                                "type": "array",
                                "items": {"$ref": "#/components/schemas/Link"}
                            },
                            "collections": {
                                "type": "array",
                                "items": {"$ref": "#/components/schemas/Collection"}
                            }
                        }
                    },
                    "Collection": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "extent": {"$ref": "#/components/schemas/Extent"},
                            "links": {
                                "type": "array",
                                "items": {"$ref": "#/components/schemas/Link"}
                            }
                        }
                    },
                    "Extent": {
                        "type": "object",
                        "properties": {
                            "spatial": {"$ref": "#/components/schemas/SpatialExtent"},
                            "temporal": {"$ref": "#/components/schemas/TemporalExtent"}
                        }
                    },
                    "SpatialExtent": {
                        "type": "object",
                        "properties": {
                            "bbox": {
                                "type": "array",
                                "items": {
                                    "type": "array",
                                    "items": {"type": "number"}
                                }
                            }
                        }
                    },
                    "TemporalExtent": {
                        "type": "object",
                        "properties": {
                            "interval": {
                                "type": "array",
                                "items": {
                                    "type": "array",
                                    "items": {"type": "string"}
                                }
                            }
                        }
                    }
                }
            }
        }
        
        return Response(openapi_spec, status=status.HTTP_200_OK)


class OGCConformanceView(APIView):
    """
    OGC API - Common: Conformance endpoint
    Returns the conformance classes implemented by this API
    """
    
    def get(self, request):
        """Return conformance classes"""
        conformance_classes = [
            "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/core",
            "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/landingPage",
            "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/html",
            "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/json",
            "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/oas30",
            "http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/core",
            "http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/geojson"
        ]
        
        return Response({
            "conformsTo": conformance_classes
        }, status=status.HTTP_200_OK)


class OGCCollectionsView(APIView):
    """
    OGC API - Features: Collections endpoint
    Returns available feature collections
    """
    
    def get(self, request):
        """Return available collections"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        # Get unique data sources as collections
        from core.models import DataSource
        data_sources = DataSource.objects.filter(is_active=True)
        
        collections = []
        for source in data_sources:
            # Get datasets for this source
            datasets = Dataset.objects.filter(
                data_source=source,
                is_public=True,
                is_available=True
            )
            
            if not datasets.exists():
                continue
                
            # Calculate spatial extent
            bbox = None
            if datasets.exclude(bbox__isnull=True).exists():
                # Get overall bounding box
                import json
                bboxes = []
                for dataset in datasets.exclude(bbox__isnull=True):
                    if dataset.bbox:
                        try:
                            bbox_data = json.loads(dataset.bbox) if isinstance(dataset.bbox, str) else dataset.bbox
                            if isinstance(bbox_data, list) and len(bbox_data) == 4:
                                bboxes.append(bbox_data)
                        except:
                            continue
                
                if bboxes:
                    min_x = min(b[0] for b in bboxes)
                    min_y = min(b[1] for b in bboxes)
                    max_x = max(b[2] for b in bboxes)
                    max_y = max(b[3] for b in bboxes)
                    bbox = [min_x, min_y, max_x, max_y]
            
            # Calculate temporal extent
            temporal_start = None
            temporal_end = None
            temporal_datasets = datasets.exclude(temporal_start__isnull=True)
            if temporal_datasets.exists():
                temporal_start = temporal_datasets.order_by('temporal_start').first().temporal_start
                temporal_end = temporal_datasets.order_by('-temporal_end').first().temporal_end or datetime.now().date()
            
            collection_id = f"datasource-{source.id}"
            
            collection = {
                "id": collection_id,
                "title": source.name,
                "description": source.description or f"Datasets from {source.name}",
                "extent": {},
                "links": [
                    {
                        "href": f"{base_url}collections/{collection_id}",
                        "rel": "self",
                        "type": "application/json",
                        "title": f"{source.name} collection"
                    },
                    {
                        "href": f"{base_url}collections/{collection_id}/items",
                        "rel": "items",
                        "type": "application/geo+json",
                        "title": f"{source.name} items"
                    }
                ],
                "itemType": "feature"
            }
            
            # Add spatial extent if available
            if bbox:
                collection["extent"]["spatial"] = {
                    "bbox": [bbox]
                }
            
            # Add temporal extent if available
            if temporal_start:
                collection["extent"]["temporal"] = {
                    "interval": [[
                        temporal_start.isoformat() if temporal_start else None,
                        temporal_end.isoformat() if temporal_end else None
                    ]]
                }
            
            collections.append(collection)
        
        return Response({
            "links": [
                {
                    "href": f"{base_url}collections",
                    "rel": "self",
                    "type": "application/json",
                    "title": "This document"
                }
            ],
            "collections": collections
        }, status=status.HTTP_200_OK)


class OGCCollectionView(APIView):
    """
    OGC API - Features: Individual collection endpoint
    Returns details for a specific collection
    """
    
    def get(self, request, collection_id):
        """Return collection details"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        # Parse collection ID
        if not collection_id.startswith('datasource-'):
            return Response({
                "code": "NotFound",
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            source_id = int(collection_id.replace('datasource-', ''))
            from core.models import DataSource
            source = DataSource.objects.get(id=source_id, is_active=True)
        except (ValueError, DataSource.DoesNotExist):
            return Response({
                "code": "NotFound", 
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get datasets for this source
        datasets = Dataset.objects.filter(
            data_source=source,
            is_public=True,
            is_available=True
        )
        
        # Calculate spatial extent
        bbox = None
        if datasets.exclude(bbox__isnull=True).exists():
            import json
            bboxes = []
            for dataset in datasets.exclude(bbox__isnull=True):
                if dataset.bbox:
                    try:
                        bbox_data = json.loads(dataset.bbox) if isinstance(dataset.bbox, str) else dataset.bbox
                        if isinstance(bbox_data, list) and len(bbox_data) == 4:
                            bboxes.append(bbox_data)
                    except:
                        continue
            
            if bboxes:
                min_x = min(b[0] for b in bboxes)
                min_y = min(b[1] for b in bboxes)
                max_x = max(b[2] for b in bboxes)
                max_y = max(b[3] for b in bboxes)
                bbox = [min_x, min_y, max_x, max_y]
        
        # Calculate temporal extent
        temporal_start = None
        temporal_end = None
        temporal_datasets = datasets.exclude(temporal_start__isnull=True)
        if temporal_datasets.exists():
            temporal_start = temporal_datasets.order_by('temporal_start').first().temporal_start
            temporal_end = temporal_datasets.order_by('-temporal_end').first().temporal_end or datetime.now().date()
        
        collection = {
            "id": collection_id,
            "title": source.name,
            "description": source.description or f"Datasets from {source.name}",
            "extent": {},
            "links": [
                {
                    "href": f"{base_url}collections/{collection_id}",
                    "rel": "self",
                    "type": "application/json",
                    "title": f"{source.name} collection"
                },
                {
                    "href": f"{base_url}collections/{collection_id}/items",
                    "rel": "items",
                    "type": "application/geo+json",
                    "title": f"{source.name} items"
                }
            ],
            "itemType": "feature"
        }
        
        # Add spatial extent if available
        if bbox:
            collection["extent"]["spatial"] = {
                "bbox": [bbox]
            }
        
        # Add temporal extent if available
        if temporal_start:
            collection["extent"]["temporal"] = {
                "interval": [[
                    temporal_start.isoformat() if temporal_start else None,
                    temporal_end.isoformat() if temporal_end else None
                ]]
            }
        
        return Response(collection, status=status.HTTP_200_OK)


class OGCCollectionItemsView(APIView):
    """
    OGC API - Features: Collection items endpoint
    Returns feature items from a specific collection
    """
    
    def get(self, request, collection_id):
        """Return items from collection as GeoJSON FeatureCollection"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        # Parse collection ID
        if not collection_id.startswith('datasource-'):
            return Response({
                "code": "NotFound",
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            source_id = int(collection_id.replace('datasource-', ''))
            from core.models import DataSource
            source = DataSource.objects.get(id=source_id, is_active=True)
        except (ValueError, DataSource.DoesNotExist):
            return Response({
                "code": "NotFound",
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get query parameters
        limit = min(int(request.query_params.get('limit', 10)), 1000)  # Max 1000 items
        offset = int(request.query_params.get('offset', 0))
        bbox_param = request.query_params.get('bbox')
        
        # Get datasets for this source
        datasets = Dataset.objects.filter(
            data_source=source,
            is_public=True,
            is_available=True
        )
        
        # Apply bbox filter if provided
        if bbox_param:
            try:
                bbox_coords = [float(x) for x in bbox_param.split(',')]
                if len(bbox_coords) == 4:
                    # Filter datasets that intersect with bbox
                    # For now, we'll use a simple overlap check on stored bbox
                    import json
                    filtered_datasets = []
                    for dataset in datasets:
                        if dataset.bbox:
                            try:
                                dataset_bbox = json.loads(dataset.bbox) if isinstance(dataset.bbox, str) else dataset.bbox
                                if isinstance(dataset_bbox, list) and len(dataset_bbox) == 4:
                                    # Check if bboxes overlap
                                    if (dataset_bbox[0] <= bbox_coords[2] and 
                                        dataset_bbox[2] >= bbox_coords[0] and
                                        dataset_bbox[1] <= bbox_coords[3] and
                                        dataset_bbox[3] >= bbox_coords[1]):
                                        filtered_datasets.append(dataset)
                            except:
                                continue
                    datasets = filtered_datasets
            except (ValueError, IndexError):
                return Response({
                    "code": "InvalidParameter",
                    "description": "Invalid bbox parameter. Expected format: west,south,east,north"
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Apply pagination
        total_count = len(datasets) if isinstance(datasets, list) else datasets.count()
        if isinstance(datasets, list):
            paginated_datasets = datasets[offset:offset + limit]
        else:
            paginated_datasets = datasets[offset:offset + limit]
        
        # Convert to GeoJSON features
        features = []
        for dataset in paginated_datasets:
            # Create basic geometry from bbox
            geometry = None
            if dataset.bbox:
                try:
                    import json
                    bbox = json.loads(dataset.bbox) if isinstance(dataset.bbox, str) else dataset.bbox
                    if isinstance(bbox, list) and len(bbox) == 4:
                        # Create polygon from bbox
                        west, south, east, north = bbox
                        geometry = {
                            "type": "Polygon",
                            "coordinates": [[
                                [west, south],
                                [east, south], 
                                [east, north],
                                [west, north],
                                [west, south]
                            ]]
                        }
                except:
                    pass
            
            # If dataset has actual geometry, use that
            if hasattr(dataset, 'geometry') and dataset.geometry:
                try:
                    from django.contrib.gis.geos import GEOSGeometry
                    geom = GEOSGeometry(dataset.geometry)
                    geometry = json.loads(geom.geojson)
                except:
                    pass
            
            # Create properties from dataset fields
            properties = {
                "id": str(dataset.id),
                "title": dataset.title,
                "description": dataset.description,
                "data_type": dataset.data_type,
                "licensing": dataset.licensing,
                "source_url": dataset.source_url,
                "last_updated": dataset.last_updated.isoformat() if dataset.last_updated else None,
                "quality_score": dataset.quality_score,
                "download_count": dataset.download_count,
                "view_count": dataset.view_count,
                "is_available": dataset.is_available
            }
            
            # Add optional fields if available
            if dataset.access_methods:
                properties["access_methods"] = dataset.access_methods
            if dataset.formats_available:
                properties["formats_available"] = dataset.formats_available
            if dataset.coordinate_system:
                properties["coordinate_system"] = dataset.coordinate_system
            if dataset.resolution_meters:
                properties["resolution_meters"] = dataset.resolution_meters
            
            feature = {
                "type": "Feature",
                "id": str(dataset.id),
                "geometry": geometry,
                "properties": properties,
                "links": [
                    {
                        "href": f"{base_url}collections/{collection_id}/items/{dataset.id}",
                        "rel": "self",
                        "type": "application/geo+json",
                        "title": f"This feature"
                    }
                ]
            }
            
            features.append(feature)
        
        # Build response
        response_data = {
            "type": "FeatureCollection",
            "features": features,
            "links": [
                {
                    "href": f"{base_url}collections/{collection_id}/items",
                    "rel": "self",
                    "type": "application/geo+json",
                    "title": "This document"
                },
                {
                    "href": f"{base_url}collections/{collection_id}",
                    "rel": "collection",
                    "type": "application/json",
                    "title": f"{source.name} collection"
                }
            ],
            "numberMatched": total_count,
            "numberReturned": len(features)
        }
        
        # Add pagination links
        if offset > 0:
            prev_offset = max(0, offset - limit)
            prev_url = f"{base_url}collections/{collection_id}/items?offset={prev_offset}&limit={limit}"
            if bbox_param:
                prev_url += f"&bbox={bbox_param}"
            response_data["links"].append({
                "href": prev_url,
                "rel": "prev",
                "type": "application/geo+json",
                "title": "Previous page"
            })
        
        if offset + limit < total_count:
            next_offset = offset + limit
            next_url = f"{base_url}collections/{collection_id}/items?offset={next_offset}&limit={limit}"
            if bbox_param:
                next_url += f"&bbox={bbox_param}"
            response_data["links"].append({
                "href": next_url,
                "rel": "next",
                "type": "application/geo+json",
                "title": "Next page"
            })
        
        return Response(response_data, status=status.HTTP_200_OK)


class OGCFeatureView(APIView):
    """
    OGC API - Features: Individual feature endpoint
    Returns a specific feature from a collection
    """
    
    def get(self, request, collection_id, feature_id):
        """Return individual feature as GeoJSON Feature"""
        base_url = request.build_absolute_uri('/api/ogc/')
        
        # Parse collection ID
        if not collection_id.startswith('datasource-'):
            return Response({
                "code": "NotFound",
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            source_id = int(collection_id.replace('datasource-', ''))
            from core.models import DataSource
            source = DataSource.objects.get(id=source_id, is_active=True)
        except (ValueError, DataSource.DoesNotExist):
            return Response({
                "code": "NotFound",
                "description": f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get specific dataset
        try:
            dataset = Dataset.objects.get(
                id=feature_id,
                data_source=source,
                is_public=True,
                is_available=True
            )
        except Dataset.DoesNotExist:
            return Response({
                "code": "NotFound",
                "description": f"Feature '{feature_id}' not found in collection '{collection_id}'"
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Create geometry
        geometry = None
        if dataset.bbox:
            try:
                import json
                bbox = json.loads(dataset.bbox) if isinstance(dataset.bbox, str) else dataset.bbox
                if isinstance(bbox, list) and len(bbox) == 4:
                    west, south, east, north = bbox
                    geometry = {
                        "type": "Polygon", 
                        "coordinates": [[
                            [west, south],
                            [east, south],
                            [east, north],
                            [west, north],
                            [west, south]
                        ]]
                    }
            except:
                pass
        
        # If dataset has actual geometry, use that
        if hasattr(dataset, 'geometry') and dataset.geometry:
            try:
                from django.contrib.gis.geos import GEOSGeometry
                geom = GEOSGeometry(dataset.geometry)
                geometry = json.loads(geom.geojson)
            except:
                pass
        
        # Create comprehensive properties
        properties = {
            "id": str(dataset.id),
            "title": dataset.title,
            "description": dataset.description,
            "data_type": dataset.data_type,
            "licensing": dataset.licensing,
            "source_url": dataset.source_url,
            "last_updated": dataset.last_updated.isoformat() if dataset.last_updated else None,
            "quality_score": dataset.quality_score,
            "metadata_completeness_score": dataset.metadata_completeness_score,
            "download_count": dataset.download_count,
            "view_count": dataset.view_count,
            "coordinate_system": dataset.coordinate_system,
            "resolution_meters": dataset.resolution_meters,
            "estimated_file_size": dataset.estimated_file_size,
            "is_available": dataset.is_available,
            "created_at": dataset.created_at.isoformat() if dataset.created_at else None,
            "updated_at": dataset.updated_at.isoformat() if dataset.updated_at else None
        }
        
        # Add optional fields
        optional_fields = [
            'access_methods', 'formats_available', 'keywords', 'topic_categories',
            'feature_types', 'license_url', 'use_limitations', 'accuracy_meters',
            'processing_level', 'lineage_statement', 'temporal_start', 'temporal_end',
            'update_frequency', 'scale_denominator', 'vector_type', 'platform',
            'instruments', 'themes', 'inspire_themes', 'semantic_tags',
            'contact_organisation', 'contact_email', 'contact_role'
        ]
        
        for field in optional_fields:
            value = getattr(dataset, field, None)
            if value is not None:
                if hasattr(value, 'isoformat'):  # Handle date fields
                    properties[field] = value.isoformat()
                else:
                    properties[field] = value
        
        feature = {
            "type": "Feature",
            "id": str(dataset.id),
            "geometry": geometry,
            "properties": properties,
            "links": [
                {
                    "href": f"{base_url}collections/{collection_id}/items/{dataset.id}",
                    "rel": "self",
                    "type": "application/geo+json",
                    "title": "This feature"
                },
                {
                    "href": f"{base_url}collections/{collection_id}",
                    "rel": "collection",
                    "type": "application/json",
                    "title": f"{source.name} collection"
                }
            ]
        }
        
        return Response(feature, status=status.HTTP_200_OK)