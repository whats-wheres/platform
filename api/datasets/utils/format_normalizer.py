"""
Format Normalizer Utility

This utility provides functions to normalize file format names from MIME types
and other technical format identifiers to human-readable format names.
"""

import re
from typing import List, Set, Dict, Optional


# MIME type to human-readable format mapping
MIME_TYPE_MAPPING = {
    # Raster formats
    'image/tiff': 'GeoTIFF',
    'image/geotiff': 'GeoTIFF',
    'image/tif': 'GeoTIFF',
    'image/png': 'PNG',
    'image/jpeg': 'JPEG',
    'image/jpg': 'JPEG',
    'application/x-hdf': 'HDF',
    'application/x-hdf4': 'HDF4',
    'application/x-hdf5': 'HDF5',
    'application/hdf': 'HDF',
    'application/netcdf': 'NetCDF',
    'application/x-netcdf': 'NetCDF',
    'application/octet-stream': 'Binary',

    # Vector formats
    'application/x-shapefile': 'Shapefile',
    'application/zip': 'ZIP',  # Often contains shapefiles
    'application/json': 'JSON',
    'application/geo+json': 'GeoJSON',
    'application/vnd.geo+json': 'GeoJSON',
    'text/xml': 'XML',
    'application/xml': 'XML',
    'application/gml+xml': 'GML',
    'application/vnd.google-earth.kml+xml': 'KML',
    'application/vnd.google-earth.kmz': 'KMZ',
    'text/csv': 'CSV',
    'application/dbase': 'DBF',
    'application/x-dbf': 'DBF',

    # Text formats
    'text/plain': 'TXT',
    'text/tab-separated-values': 'TSV',
    'application/pdf': 'PDF',

    # Web service formats
    'application/vnd.ogc.wms_xml': 'WMS',
    'application/vnd.ogc.wfs_xml': 'WFS',
    'application/vnd.ogc.wcs_xml': 'WCS',
    'application/vnd.ogc.gml': 'GML',
    'application/atom+xml': 'Atom',
    'application/rss+xml': 'RSS',

    # Other common formats
    'application/x-sqlite3': 'SQLite',
    'application/vnd.sqlite3': 'SQLite',
    'application/x-esri-shape': 'Shapefile',
    'application/x-esri-shapefile': 'Shapefile',
    'application/x-tar': 'TAR',
    'application/gzip': 'GZIP',
    'application/x-gzip': 'GZIP',
    'application/octet-stream': 'Binary',
    'application/vnd.google-earth.kml+xml': 'KML',
}

# Alternative format name mappings (for formats that might be specified differently)
FORMAT_ALTERNATIVES = {
    'geotiff': 'GeoTIFF',
    'tiff': 'GeoTIFF',
    'tif': 'GeoTIFF',
    'shp': 'Shapefile',
    'shapefile': 'Shapefile',
    'esri shapefile': 'Shapefile',
    'geojson': 'GeoJSON',
    'json': 'JSON',
    'kml': 'KML',
    'kmz': 'KMZ',
    'gml': 'GML',
    'csv': 'CSV',
    'xml': 'XML',
    'pdf': 'PDF',
    'txt': 'TXT',
    'hdf': 'HDF',
    'hdf4': 'HDF4',
    'hdf5': 'HDF5',
    'netcdf': 'NetCDF',
    'nc': 'NetCDF',
    'sqlite': 'SQLite',
    'db': 'SQLite',
    'wms': 'WMS',
    'wfs': 'WFS',
    'wcs': 'WCS',
    'png': 'PNG',
    'jpeg': 'JPEG',
    'jpg': 'JPEG',
    'gif': 'GIF',
    'bmp': 'BMP',
    'img': 'IMG',
    'zip': 'ZIP',
    'tar': 'TAR',
    'gz': 'GZIP',
    'gzip': 'GZIP',
    'rar': 'RAR',
    '7z': '7ZIP',
    'mtl': 'MTL',  # Landsat metadata
    'quakeml': 'QuakeML',  # Earthquake data
    'dbf': 'DBF',
    'prj': 'PRJ',  # Shapefile projection
    'shx': 'SHX',  # Shapefile index
}


def normalize_format_name(format_string: str) -> str:
    """
    Normalize a single format name from MIME type or alternative format to human-readable name.

    Args:
        format_string: Format identifier (MIME type, file extension, or format name)

    Returns:
        Human-readable format name
    """
    if not format_string or not isinstance(format_string, str):
        return format_string or ''

    # Clean the input
    cleaned = format_string.lower().strip()

    # Remove common prefixes/suffixes
    cleaned = re.sub(r'^(application/|image/|text/|audio/|video/)', '', cleaned)
    cleaned = re.sub(r'^(x-|vnd\.)', '', cleaned)
    cleaned = cleaned.replace('_', ' ').replace('-', ' ')

    # Check direct MIME type mapping first
    if format_string.lower() in MIME_TYPE_MAPPING:
        return MIME_TYPE_MAPPING[format_string.lower()]

    # Check alternative format mappings
    if cleaned in FORMAT_ALTERNATIVES:
        return FORMAT_ALTERNATIVES[cleaned]

    # Check if it's already a well-known format name (case-insensitive)
    known_formats = set(MIME_TYPE_MAPPING.values()) | set(FORMAT_ALTERNATIVES.values())
    for known_format in known_formats:
        if cleaned == known_format.lower():
            return known_format

    # Handle special cases
    if 'shapefile' in cleaned or 'shape' in cleaned:
        return 'Shapefile'
    elif 'geotiff' in cleaned or 'geotif' in cleaned:
        return 'GeoTIFF'
    elif 'geojson' in cleaned:
        return 'GeoJSON'
    elif 'netcdf' in cleaned:
        return 'NetCDF'
    elif 'sqlite' in cleaned:
        return 'SQLite'
    elif 'esri' in cleaned:
        return 'Shapefile'

    # If no mapping found, return the cleaned version with proper capitalization
    # Special handling for MIME-type formats that didn't match our mappings
    if '/' in format_string:
        # For MIME types, extract the subtype and normalize it
        try:
            main_type, sub_type = format_string.split('/', 1)
            # Remove 'x-' prefix and other technical prefixes
            sub_type = re.sub(r'^(x-|vnd\.)', '', sub_type)
            # Convert to proper format name
            if sub_type.lower() in ['json', 'geojson', 'geo+json']:
                return 'JSON' if sub_type.lower() == 'json' else 'GeoJSON'
            elif sub_type.lower() in ['hdf', 'hdf4', 'hdf5']:
                return 'HDF5' if '5' in sub_type else 'HDF'
            elif sub_type.lower() in ['xml', 'gml+xml']:
                return 'GML' if 'gml' in sub_type.lower() else 'XML'
            elif sub_type.lower() in ['zip', 'gzip']:
                return 'ZIP' if 'zip' in sub_type.lower() else 'GZIP'
            elif sub_type.lower() == 'kml+xml':
                return 'KML'
            elif sub_type.lower() == 'octet-stream':
                return 'Binary'
            else:
                return sub_type.upper() if len(sub_type) <= 4 else sub_type.title()
        except ValueError:
            # Fallback if split fails
            pass

    return format_string.upper() if len(format_string) <= 4 else format_string.title()


def normalize_format_list(formats: List[str]) -> List[str]:
    """
    Normalize a list of format names, removing duplicates and sorting.

    Args:
        formats: List of format identifiers

    Returns:
        List of normalized, deduplicated format names
    """
    if not formats:
        return []

    normalized_set = set()
    for format_str in formats:
        if format_str:  # Skip empty/None values
            normalized = normalize_format_name(format_str)
            if normalized and normalized not in normalized_set:
                normalized_set.add(normalized)

    return sorted(list(normalized_set))


def is_mime_type(format_string: str) -> bool:
    """
    Check if a format string appears to be a MIME type.

    Args:
        format_string: Format identifier

    Returns:
        True if it looks like a MIME type
    """
    if not format_string or not isinstance(format_string, str):
        return False

    # Basic MIME type pattern: type/subtype
    return bool(re.match(r'^[a-zA-Z][a-zA-Z0-9]*[+-]?[a-zA-Z0-9]*\/[a-zA-Z0-9][a-zA-Z0-9\-\+\.]*$', format_string.strip()))


def get_format_category(format_name: str) -> str:
    """
    Get the category of a format (raster, vector, text, etc.).

    Args:
        format_name: Normalized format name

    Returns:
        Format category
    """
    format_name = format_name.upper()

    raster_formats = {'GEOTIFF', 'PNG', 'JPEG', 'JPG', 'GIF', 'BMP', 'HDF', 'HDF4', 'HDF5', 'NETCDF', 'IMG'}
    vector_formats = {'SHAPEFILE', 'GEOJSON', 'JSON', 'KML', 'KMZ', 'GML', 'DBF', 'PRJ', 'SHX'}
    text_formats = {'CSV', 'TXT', 'TSV', 'XML', 'PDF', 'MTL'}
    service_formats = {'WMS', 'WFS', 'WCS', 'ATOM', 'RSS'}
    archive_formats = {'ZIP', 'TAR', 'GZIP', 'RAR', '7ZIP'}
    database_formats = {'SQLITE', 'DB'}

    if format_name in raster_formats:
        return 'raster'
    elif format_name in vector_formats:
        return 'vector'
    elif format_name in text_formats:
        return 'text'
    elif format_name in service_formats:
        return 'service'
    elif format_name in archive_formats:
        return 'archive'
    elif format_name in database_formats:
        return 'database'
    else:
        return 'other'


def format_summary_stats(formats: List[str]) -> Dict[str, int]:
    """
    Generate summary statistics for a list of formats.

    Args:
        formats: List of format names

    Returns:
        Dictionary with format category counts
    """
    stats = {
        'raster': 0,
        'vector': 0,
        'text': 0,
        'service': 0,
        'archive': 0,
        'database': 0,
        'other': 0,
        'total': 0
    }

    for format_name in formats:
        if format_name:
            category = get_format_category(format_name)
            stats[category] += 1
            stats['total'] += 1

    return stats