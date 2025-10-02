from rest_framework import serializers
from typing import Any, Dict
from django.urls import reverse


class STACLinkSerializer(serializers.Serializer):
    href = serializers.CharField()
    rel = serializers.CharField()
    type = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    title = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class STACItemSerializer(serializers.Serializer):
    """Serialize a Dataset to a STAC Item."""
    def to_representation(self, obj):
        request = self.context.get('request') if hasattr(self, 'context') else None

        # Geometry
        geometry = None
        try:
            if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.geometry:
                import json
                geometry = json.loads(obj.coverage.geometry.geojson)
        except Exception:
            geometry = None

        # BBOX
        bbox = None
        try:
            if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.bbox:
                # Extract bbox as [minx, miny, maxx, maxy] from GEOS geometry extent
                extent = obj.coverage.bbox.extent
                bbox = [extent[0], extent[1], extent[2], extent[3]]  # [minx, miny, maxx, maxy]
        except Exception:
            bbox = None

        # Properties
        from .utils import build_stac_properties, dataset_to_stac_assets
        properties: Dict[str, Any] = build_stac_properties(obj)

        # Assets
        assets = dataset_to_stac_assets(obj)

        # Collection reference (use data_source id if available)
        collection_id = None
        try:
            if hasattr(obj, 'data_source') and obj.data_source:
                collection_id = str(obj.data_source.id)
        except Exception:
            collection_id = None

        item: Dict[str, Any] = {
            'stac_version': '1.0.0',
            'type': 'Feature',
            'id': str(getattr(obj, 'id', '')),
            'collection': collection_id,
            'geometry': geometry,
            'bbox': bbox,
            'properties': properties,
            'assets': assets,
            'links': [],
        }

        # Links
        if request and collection_id:
            base = request.build_absolute_uri(reverse('stac:stac_landing_page'))
            item['links'] = [
                {
                    'href': f"{base}collections/{collection_id}/items/{item['id']}",
                    'rel': 'self',
                    'type': 'application/geo+json',
                    'title': 'This item'
                },
                {
                    'href': f"{base}collections/{collection_id}",
                    'rel': 'collection',
                    'type': 'application/json',
                    'title': 'Parent collection'
                }
            ]

        return item


class STACItemCollectionSerializer(serializers.Serializer):
    type = serializers.CharField(default='FeatureCollection')
    features = STACItemSerializer(many=True)
    links = STACLinkSerializer(many=True, required=False)
    numberMatched = serializers.IntegerField(required=False)
    numberReturned = serializers.IntegerField(required=False)


class STACCatalogSerializer(serializers.Serializer):
    stac_version = serializers.CharField(default='1.0.0')
    type = serializers.CharField(default='Catalog')
    id = serializers.CharField(default='whatswhere-stac')
    title = serializers.CharField(default='GIS Data Platform - STAC API')
    description = serializers.CharField(default='STAC API endpoints for dataset discovery')
    links = STACLinkSerializer(many=True)


class STACCollectionSerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_null=True)
    extent = serializers.DictField()
    license = serializers.CharField(required=False, allow_null=True)
    links = STACLinkSerializer(many=True)
    summaries = serializers.DictField(required=False)

    def to_representation(self, obj):
        request = self.context.get('request')
        from datasets.models import Dataset
        from .utils import calculate_collection_extent

        # Determine datasets for this collection
        datasets_qs = Dataset.objects.public().with_related()
        title = None
        description = None

        # Object can be DataSource or DatasetCollection
        try:
            from core.models import DataSource
            from datasets.datasets_models import DatasetCollection

            if isinstance(obj, DataSource):
                datasets_qs = datasets_qs.filter(data_source=obj).prefetch_related('endpoints')
                title = getattr(obj, 'name', None)
                description = getattr(obj, 'description', None)
                cid = str(obj.id)
            elif isinstance(obj, DatasetCollection):
                datasets_qs = obj.datasets.filter(is_public=True, is_active=True).select_related('coverage', 'usage', 'metadata', 'data_source').prefetch_related('endpoints', 'country_links__country', 'classification_links__classification')
                title = getattr(obj, 'name', None)
                description = getattr(obj, 'description', None)
                cid = str(obj.id)
            else:
                cid = str(getattr(obj, 'id', 'collection'))
        except Exception:
            cid = str(getattr(obj, 'id', 'collection'))

        extent = calculate_collection_extent(datasets_qs)

        # Summaries (simple unique lists)
        data_types = list(datasets_qs.values_list('data_type', flat=True).distinct())

        # Optimized formats collection using prefetch_related and set operations
        formats = set()
        # Get all endpoints for these datasets in one query
        from datasets.models.normalized_schema import DatasetEndpoint
        endpoint_formats = DatasetEndpoint.objects.filter(
            dataset__in=datasets_qs
        ).values_list('formats_available', flat=True)

        # Build formats set from all endpoint format lists
        for fmt_list in endpoint_formats:
            if fmt_list:  # Check if not None/empty
                formats.update(fmt_list)

        base = request.build_absolute_uri(reverse('stac:stac_landing_page')) if request else ''
        links = [
            {
                'href': f"{base}collections/{cid}",
                'rel': 'self',
                'type': 'application/json',
                'title': title or 'Collection'
            },
            {
                'href': f"{base}collections/{cid}/items",
                'rel': 'items',
                'type': 'application/geo+json',
                'title': 'Items'
            },
        ]

        return {
            'id': cid,
            'title': title,
            'description': description,
            'extent': extent,
            'license': 'various',
            'links': links,
            'summaries': {
                'data_type': data_types,
                'formats': sorted(formats),
            }
        }

