import json
from datetime import datetime
from typing import Optional, Tuple, Dict, Any


def build_stac_link(request, rel: str, href: str, media_type: Optional[str] = None, title: Optional[str] = None) -> Dict[str, Any]:
    """Build a STAC-compliant link object with absolute URL."""
    absolute = href
    # If href looks relative, make absolute using request
    if href and href.startswith('/'):
        absolute = request.build_absolute_uri(href)
    elif href and href.startswith('?'):
        absolute = request.build_absolute_uri(request.path + href)

    link: Dict[str, Any] = {
        'href': absolute,
        'rel': rel,
    }
    if media_type:
        link['type'] = media_type
    if title:
        link['title'] = title
    return link


def calculate_collection_extent(datasets_qs) -> Dict[str, Any]:
    """Calculate STAC extent object from a queryset of datasets."""
    # Spatial extent from coverage.bbox if available
    bboxes = []
    min_start = None
    max_end = None

    for ds in datasets_qs:
        # BBOX: derive from coverage.bbox.extent
        bbox = None
        try:
            if hasattr(ds, 'coverage') and ds.coverage and ds.coverage.bbox:
                # Extract bbox as [west, south, east, north] from GEOS geometry extent
                extent = ds.coverage.bbox.extent
                bbox = [extent[0], extent[1], extent[2], extent[3]]  # [minx, miny, maxx, maxy]
        except Exception:
            bbox = None
        if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
            bboxes.append(bbox)

        # Temporal extent
        start = getattr(ds, 'temporal_start', None)
        end = getattr(ds, 'temporal_end', None)
        if start:
            min_start = start if min_start is None else min(start, min_start)
        if end:
            max_end = end if max_end is None else max(end, max_end)

    # Merge bboxes to one encompassing bbox if multiple
    if bboxes:
        west = min(b[0] for b in bboxes)
        south = min(b[1] for b in bboxes)
        east = max(b[2] for b in bboxes)
        north = max(b[3] for b in bboxes)
        bbox_agg = [[west, south, east, north]]
    else:
        bbox_agg = []

    # Format temporal values consistently
    start_str = None
    end_str = None

    if min_start:
        if hasattr(min_start, 'isoformat'):
            start_str = min_start.isoformat()
        else:
            # Handle date objects that might not have isoformat
            try:
                start_str = min_start.isoformat()
            except AttributeError:
                start_str = str(min_start)

    if max_end:
        if hasattr(max_end, 'isoformat'):
            end_str = max_end.isoformat()
        else:
            # Handle date objects that might not have isoformat
            try:
                end_str = max_end.isoformat()
            except AttributeError:
                end_str = str(max_end)

    interval = [[start_str, end_str]]

    return {
        'spatial': {
            'bbox': bbox_agg
        },
        'temporal': {
            'interval': interval
        }
    }


def dataset_to_stac_assets(dataset) -> Dict[str, Any]:
    """Convert dataset endpoints and declared assets to STAC assets structure."""
    assets: Dict[str, Any] = {}
    # DatasetAsset models (declared assets)
    try:
        from datasets.datasets_models import DatasetAsset
        if hasattr(dataset, 'datasetasset_set') or hasattr(dataset, 'assets'):
            # Use related manager if available via reverse relation name 'assets'
            related = getattr(dataset, 'assets', None) or getattr(dataset, 'datasetasset_set', None)
            if related is not None:
                for asset in related.all():
                    key = getattr(asset, 'key', None) or f"asset-{asset.id}"
                    assets[str(key)] = {
                        'href': getattr(asset, 'href', ''),
                        'type': getattr(asset, 'media_type', None),
                        'title': getattr(asset, 'title', None),
                        'roles': ['data']
                    }
    except Exception:
        # If DatasetAsset not available or relation missing, ignore
        pass

    # DatasetEndpoint models as assets
    try:
        endpoints = getattr(dataset, 'endpoints', None)
        if endpoints is not None:
            for ep in endpoints.all():
                key = f"endpoint-{ep.id}"
                roles = ['data']
                method = getattr(ep, 'method', '') or ''
                if method:
                    roles.append(method)
                media_type = None
                fmts = getattr(ep, 'formats_available', None)
                if isinstance(fmts, (list, tuple)) and fmts:
                    # Map a few common formats to media types
                    fmt = str(fmts[0]).lower()
                    if fmt in ('geojson', 'json'):
                        media_type = 'application/geo+json'
                    elif fmt in ('tiff', 'geotiff', 'tif'):
                        media_type = 'image/tiff; application=geotiff'
                assets[key] = {
                    'href': getattr(ep, 'url', ''),
                    'type': media_type,
                    'title': getattr(ep, 'layer_name', None) or getattr(dataset, 'title', None),
                    'roles': roles,
                }
    except Exception:
        pass

    return assets


def parse_stac_datetime(datetime_param: Optional[str]) -> Tuple[Optional[datetime], Optional[datetime]]:
    """
    Parse STAC datetime parameter which may be:
    - a single RFC 3339 datetime
    - an interval 'start/end' where either side may be '..'
    Returns (start, end) datetimes (or None if not provided)
    """
    if not datetime_param:
        return None, None
    try:
        if '/' in datetime_param:
            start_s, end_s = datetime_param.split('/', 1)
            start_dt = None if start_s.strip() in ('', '..') else datetime.fromisoformat(start_s.replace('Z', '+00:00'))
            end_dt = None if end_s.strip() in ('', '..') else datetime.fromisoformat(end_s.replace('Z', '+00:00'))
            return start_dt, end_dt
        # Single datetime
        dt = datetime.fromisoformat(datetime_param.replace('Z', '+00:00'))
        return dt, dt
    except Exception:
        return None, None


def build_stac_properties(dataset) -> Dict[str, Any]:
    """Extract dataset metadata into STAC Item properties."""
    props: Dict[str, Any] = {
        'title': getattr(dataset, 'title', None),
        'description': getattr(dataset, 'description', None),
        'created': getattr(dataset, 'created_at', None) and dataset.created_at.isoformat(),
        'updated': getattr(dataset, 'updated_at', None) and dataset.updated_at.isoformat(),
    }
    # Temporal
    start = getattr(dataset, 'temporal_start', None)
    end = getattr(dataset, 'temporal_end', None)
    if start and end and start == end:
        props['datetime'] = start.isoformat()
    else:
        if start:
            props['start_datetime'] = start.isoformat()
        if end:
            props['end_datetime'] = end.isoformat()
    # License mapping
    license_val = getattr(dataset, 'licensing', None)
    if license_val:
        props['license'] = str(license_val)
    return props

