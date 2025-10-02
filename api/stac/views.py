from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from urllib.parse import urlencode
from django.urls import reverse

from datasets.models import Dataset
from datasets.datasets_models import DatasetCollection
from core.models import DataSource

from .serializers import (
    STACCatalogSerializer,
    STACCollectionSerializer,
    STACItemSerializer,
    STACItemCollectionSerializer,
)
from .utils import parse_stac_datetime


class STACLandingPageView(APIView):
    def get(self, request):
        base_url = request.build_absolute_uri(reverse('stac:stac_landing_page'))
        links = [
            {
                'href': base_url,
                'rel': 'self',
                'type': 'application/json',
                'title': 'This document'
            },
            {
                'href': f'{base_url}api',
                'rel': 'service-desc',
                'type': 'application/vnd.oai.openapi+json;version=3.0',
                'title': 'OpenAPI specification'
            },
            {
                'href': f'{base_url}conformance',
                'rel': 'conformance',
                'type': 'application/json',
                'title': 'Conformance classes'
            },
            {
                'href': f'{base_url}collections',
                'rel': 'data',
                'type': 'application/json',
                'title': 'Collections'
            },
            {
                'href': f'{base_url}search',
                'rel': 'search',
                'type': 'application/geo+json',
                'title': 'Item search'
            }
        ]

        serializer = STACCatalogSerializer(data={'links': links})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class STACConformanceView(APIView):
    def get(self, request):
        conforms = [
            # STAC API
            'https://api.stacspec.org/v1.0.0/core',
            'https://api.stacspec.org/v1.0.0/collections',
            'https://api.stacspec.org/v1.0.0/item-search',
            # OGC API Features (GeoJSON)
            'http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/core',
            'http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/geojson',
        ]
        return Response({'conformsTo': conforms}, status=status.HTTP_200_OK)


class STACAPIDefinitionView(APIView):
    def get(self, request):
        base_url = request.build_absolute_uri(reverse('stac:stac_landing_page'))
        spec = {
            'openapi': '3.0.3',
            'info': {
                'title': 'GIS Data Platform - STAC API',
                'version': '1.0.0',
                'description': 'STAC API endpoints for dataset discovery',
            },
            'servers': [{'url': base_url}],
            'paths': {
                '/': {'get': {'summary': 'STAC landing page'}},
                '/conformance': {'get': {'summary': 'Conformance classes'}},
                '/collections': {'get': {'summary': 'List collections'}},
                '/collections/{collectionId}': {'get': {'summary': 'Get collection'}},
                '/collections/{collectionId}/items': {'get': {'summary': 'List items'}},
                '/collections/{collectionId}/items/{itemId}': {'get': {'summary': 'Get item'}},
                '/search': {'get': {'summary': 'Search items'}, 'post': {'summary': 'Search items'}},
            }
        }
        return Response(spec, status=status.HTTP_200_OK)


class STACCollectionsView(APIView):
    def get(self, request):
        base_url = request.build_absolute_uri(reverse('stac:stac_landing_page'))

        collections = []

        # Include DataSource as collections (active only), only with datasets
        sources = DataSource.objects.filter(is_active=True)
        for src in sources:
            ds_qs = Dataset.objects.public().with_related().filter(data_source=src)
            if not ds_qs.exists():
                continue
            data = STACCollectionSerializer(src, context={'request': request}).data
            collections.append(data)

        # Include DatasetCollection as collections, only with datasets
        dataset_collections = DatasetCollection.objects.all().prefetch_related('datasets')
        for col in dataset_collections:
            ds_qs = col.datasets.filter(is_public=True, is_active=True)
            if not ds_qs.exists():
                continue
            data = STACCollectionSerializer(col, context={'request': request}).data
            collections.append(data)

        return Response({
            'links': [
                {
                    'href': f'{base_url}collections',
                    'rel': 'self',
                    'type': 'application/json',
                    'title': 'This document'
                },
                {
                    'href': f'{base_url}',
                    'rel': 'root',
                    'type': 'application/json',
                    'title': 'STAC root catalog'
                },
            ],
            'collections': collections
        }, status=status.HTTP_200_OK)


class STACCollectionView(APIView):
    def get(self, request, collection_id: str):
        # Try DataSource first
        collection_obj = None
        try:
            collection_obj = DataSource.objects.get(id=collection_id, is_active=True)
        except (DataSource.DoesNotExist, ValueError):
            # Try DatasetCollection
            try:
                collection_obj = DatasetCollection.objects.get(id=collection_id)
            except (DatasetCollection.DoesNotExist, ValueError):
                collection_obj = None

        if collection_obj is None:
            return Response({
                'code': 'NotFound',
                'description': f"Collection '{collection_id}' not found"
            }, status=status.HTTP_404_NOT_FOUND)

        data = STACCollectionSerializer(collection_obj, context={'request': request}).data
        return Response(data, status=status.HTTP_200_OK)


class STACItemsView(APIView):
    def get(self, request, collection_id: str):
        base_url = request.build_absolute_uri(reverse('stac:stac_landing_page'))
        # Identify collection
        collection_obj = None
        qs = None

        try:
            # Try DataSource first
            collection_obj = DataSource.objects.get(id=collection_id, is_active=True)
            qs = Dataset.objects.public().with_related().filter(data_source=collection_obj)
        except (DataSource.DoesNotExist, ValueError):
            try:
                # Try DatasetCollection
                collection_obj = DatasetCollection.objects.get(id=collection_id)
                qs = collection_obj.datasets.filter(is_public=True, is_active=True).select_related('coverage', 'usage', 'metadata', 'data_source').prefetch_related('endpoints', 'country_links__country', 'classification_links__classification')
            except (DatasetCollection.DoesNotExist, ValueError):
                return Response({
                    'code': 'NotFound',
                    'description': f"Collection '{collection_id}' not found"
                }, status=status.HTTP_404_NOT_FOUND)

        # Query parameters with validation
        bbox_param = request.query_params.get('bbox')
        datetime_param = request.query_params.get('datetime')

        # Validate and sanitize pagination parameters
        try:
            limit = int(request.query_params.get('limit', 10))
            limit = max(1, min(limit, 1000))  # Clamp between 1 and 1000
        except (ValueError, TypeError):
            limit = 10

        try:
            offset = int(request.query_params.get('offset', 0))
            offset = max(0, offset)  # Ensure non-negative
        except (ValueError, TypeError):
            offset = 0

        # Spatial filter
        if bbox_param:
            try:
                parts = [float(x) for x in bbox_param.split(',')]
                if len(parts) == 4:
                    qs = qs.within_bbox(parts[0], parts[1], parts[2], parts[3])
            except Exception:
                pass

        # Temporal filter
        start_dt, end_dt = parse_stac_datetime(datetime_param)
        if start_dt or end_dt:
            qs = qs.within_temporal_range(start_dt, end_dt)

        total = qs.count()
        items = list(qs[offset:offset + limit])

        serializer = STACItemSerializer(items, many=True, context={'request': request})

        # Build query parameters preserving current filters
        query_params = {}
        if bbox_param:
            query_params['bbox'] = bbox_param
        if datetime_param:
            query_params['datetime'] = datetime_param

        # Links
        self_params = query_params.copy()
        self_params.update({'offset': offset, 'limit': limit})
        links = [
            {
                'href': f"{base_url}collections/{collection_id}/items?{urlencode(self_params)}",
                'rel': 'self',
                'type': 'application/geo+json'
            },
            {
                'href': f"{base_url}collections/{collection_id}",
                'rel': 'collection',
                'type': 'application/json'
            },
        ]
        if offset > 0:
            prev_off = max(0, offset - limit)
            prev_params = query_params.copy()
            prev_params.update({'offset': prev_off, 'limit': limit})
            links.append({
                'href': f"{base_url}collections/{collection_id}/items?{urlencode(prev_params)}",
                'rel': 'prev',
                'type': 'application/geo+json'
            })
        if offset + limit < total:
            next_off = offset + limit
            next_params = query_params.copy()
            next_params.update({'offset': next_off, 'limit': limit})
            links.append({
                'href': f"{base_url}collections/{collection_id}/items?{urlencode(next_params)}",
                'rel': 'next',
                'type': 'application/geo+json'
            })

        collection_data = {
            'features': serializer.data,
            'links': links,
            'numberMatched': total,
            'numberReturned': len(items)
        }
        collection_serializer = STACItemCollectionSerializer(data=collection_data)
        collection_serializer.is_valid(raise_exception=True)
        return Response(collection_serializer.data, status=status.HTTP_200_OK)


class STACItemView(APIView):
    def get(self, request, collection_id: str, item_id: str):
        # Try to find the dataset in either DataSource or DatasetCollection
        ds = None

        try:
            # Try DataSource first
            source = DataSource.objects.get(id=collection_id, is_active=True)
            ds = Dataset.objects.public().with_related().get(id=item_id, data_source=source)
        except (DataSource.DoesNotExist, ValueError, Dataset.DoesNotExist):
            try:
                # Try DatasetCollection
                collection = DatasetCollection.objects.get(id=collection_id)
                ds = collection.datasets.filter(is_public=True, is_active=True).select_related('coverage', 'usage', 'metadata', 'data_source').prefetch_related('endpoints', 'country_links__country', 'classification_links__classification').get(id=item_id)
            except (DatasetCollection.DoesNotExist, ValueError, Dataset.DoesNotExist):
                pass

        if ds is None:
            return Response({
                'code': 'NotFound',
                'description': f"Item '{item_id}' not found in collection '{collection_id}'"
            }, status=status.HTTP_404_NOT_FOUND)

        data = STACItemSerializer(ds, context={'request': request}).data
        return Response(data, status=status.HTTP_200_OK)


class STACSearchView(APIView):
    def get(self, request):
        return self._search(request)

    def post(self, request):
        return self._search(request)

    def _search(self, request):
        base_url = request.build_absolute_uri(reverse('stac:stac_landing_page'))
        params = request.data if request.method == 'POST' else request.query_params

        bbox_param = params.get('bbox')
        datetime_param = params.get('datetime')
        collections = params.get('collections')
        ids = params.get('ids')

        # Validate and sanitize pagination parameters
        try:
            limit = int(params.get('limit', 10))
            limit = max(1, min(limit, 1000))  # Clamp between 1 and 1000
        except (ValueError, TypeError):
            limit = 10

        try:
            offset = int(params.get('offset', 0))
            offset = max(0, offset)  # Ensure non-negative
        except (ValueError, TypeError):
            offset = 0

        qs = Dataset.objects.public().with_related()

        # Collections filter
        if collections:
            col_ids = collections
            if isinstance(col_ids, str):
                try:
                    col_ids = [c for c in col_ids.split(',') if c]
                except Exception:
                    col_ids = [col_ids]
            qs = qs.filter(data_source__id__in=col_ids)

        # IDs filter
        if ids:
            id_list = ids
            if isinstance(id_list, str):
                try:
                    id_list = [i for i in id_list.split(',') if i]
                except Exception:
                    id_list = [id_list]
            qs = qs.filter(id__in=id_list)

        # Spatial filter
        if bbox_param:
            try:
                if isinstance(bbox_param, (list, tuple)):
                    parts = [float(x) for x in bbox_param]
                else:
                    parts = [float(x) for x in str(bbox_param).split(',')]
                if len(parts) == 4:
                    qs = qs.within_bbox(parts[0], parts[1], parts[2], parts[3])
            except Exception:
                pass

        # Temporal filter
        start_dt, end_dt = parse_stac_datetime(datetime_param)
        if start_dt or end_dt:
            qs = qs.within_temporal_range(start_dt, end_dt)

        total = qs.count()
        items = list(qs[offset:offset + limit])

        serializer = STACItemSerializer(items, many=True, context={'request': request})

        # Build query parameters preserving current filters
        query_params = {}
        if bbox_param:
            query_params['bbox'] = bbox_param if isinstance(bbox_param, str) else ','.join(map(str, bbox_param))
        if datetime_param:
            query_params['datetime'] = datetime_param
        if collections:
            query_params['collections'] = collections if isinstance(collections, str) else ','.join(collections)
        if ids:
            query_params['ids'] = ids if isinstance(ids, str) else ','.join(ids)

        # Links
        self_params = query_params.copy()
        self_params.update({'offset': offset, 'limit': limit})
        links = [
            {
                'href': f"{base_url}search?{urlencode(self_params)}",
                'rel': 'self',
                'type': 'application/geo+json'
            }
        ]
        if offset > 0:
            prev_off = max(0, offset - limit)
            prev_params = query_params.copy()
            prev_params.update({'offset': prev_off, 'limit': limit})
            links.append({
                'href': f"{base_url}search?{urlencode(prev_params)}",
                'rel': 'prev',
                'type': 'application/geo+json'
            })
        if offset + limit < total:
            next_off = offset + limit
            next_params = query_params.copy()
            next_params.update({'offset': next_off, 'limit': limit})
            links.append({
                'href': f"{base_url}search?{urlencode(next_params)}",
                'rel': 'next',
                'type': 'application/geo+json'
            })

        collection_data = {
            'features': serializer.data,
            'links': links,
            'numberMatched': total,
            'numberReturned': len(items)
        }
        collection_serializer = STACItemCollectionSerializer(data=collection_data)
        collection_serializer.is_valid(raise_exception=True)
        return Response(collection_serializer.data, status=status.HTTP_200_OK)

