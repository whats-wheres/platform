"""
Format standardization utilities for displaying consistent format names to users.

This module provides utilities to convert technical MIME types and various format
representations into user-friendly, standardised format names.
"""

# User-friendly format display names
FORMAT_DISPLAY_NAMES = {
    # JSON formats
    'application/json': 'JSON',
    'text/json': 'JSON',
    'json': 'JSON',
    'JSON': 'JSON',

    # CSV formats
    'text/csv': 'CSV',
    'application/csv': 'CSV',
    'csv': 'CSV',
    'CSV': 'CSV',

    # Archive formats
    'application/zip': 'ZIP',
    'application/x-zip-compressed': 'ZIP',
    'zip': 'ZIP',
    'ZIP': 'ZIP',

    # Shapefile formats
    'application/x-esri-shapefile': 'Shapefile',
    'application/octet-stream': 'Shapefile',  # Often used for .shp files
    'shapefile': 'Shapefile',
    'Shapefile': 'Shapefile',
    'SHP': 'Shapefile',
    'shp': 'Shapefile',

    # GeoJSON formats
    'application/geo+json': 'GeoJSON',
    'application/vnd.geo+json': 'GeoJSON',
    'geojson': 'GeoJSON',
    'GeoJSON': 'GeoJSON',

    # GML formats
    'application/gml+xml': 'GML',
    'text/xml': 'GML',  # Sometimes used for GML
    'gml': 'GML',
    'GML': 'GML',

    # Image formats
    'image/tiff': 'GeoTIFF',
    'image/tif': 'GeoTIFF',
    'geotiff': 'GeoTIFF',
    'GeoTIFF': 'GeoTIFF',
    'tiff': 'GeoTIFF',
    'TIFF': 'GeoTIFF',
    'tif': 'GeoTIFF',
    'TIF': 'GeoTIFF',
    'image/png': 'PNG',
    'png': 'PNG',
    'PNG': 'PNG',
    'image/jpeg': 'JPEG',
    'jpeg': 'JPEG',
    'JPEG': 'JPEG',
    'jpg': 'JPEG',
    'JPG': 'JPEG',

    # KML formats
    'application/vnd.google-earth.kml+xml': 'KML',
    'application/vnd.google-earth.kmz': 'KMZ',
    'kml': 'KML',
    'KML': 'KML',
    'kmz': 'KMZ',
    'KMZ': 'KMZ',

    # HDF formats
    'application/x-hdf': 'HDF',
    'hdf': 'HDF',
    'HDF': 'HDF',
    'hdf4': 'HDF4',
    'HDF4': 'HDF4',
    'hdf5': 'HDF5',
    'HDF5': 'HDF5',

    # NetCDF formats
    'application/x-netcdf': 'NetCDF',
    'netcdf': 'NetCDF',
    'NetCDF': 'NetCDF',
    'nc': 'NetCDF',
    'NC': 'NetCDF',

    # Excel formats
    'application/vnd.ms-excel': 'Excel',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'Excel',
    'excel': 'Excel',
    'Excel': 'Excel',
    'xls': 'Excel',
    'XLS': 'Excel',
    'xlsx': 'Excel',
    'XLSX': 'Excel',

    # Text formats
    'text/plain': 'Text',
    'text/tab-separated-values': 'TSV',
    'txt': 'Text',
    'TXT': 'Text',
    'tsv': 'TSV',
    'TSV': 'TSV',

    # XML formats
    'application/xml': 'XML',
    'text/xml': 'XML',
    'xml': 'XML',
    'XML': 'XML',

    # PDF formats
    'application/pdf': 'PDF',
    'pdf': 'PDF',
    'PDF': 'PDF',

    # Other geospatial formats
    'application/x-esri-geodatabase': 'Geodatabase',
    'geodatabase': 'Geodatabase',
    'gdb': 'Geodatabase',
    'GDB': 'Geodatabase',
    'application/x-mapinfo-tab': 'MapInfo TAB',
    'tab': 'MapInfo TAB',
    'TAB': 'MapInfo TAB',
}

# Format categories for grouping
FORMAT_CATEGORIES = {
    'vector': ['Shapefile', 'GeoJSON', 'GML', 'KML', 'KMZ', 'MapInfo TAB', 'Geodatabase'],
    'raster': ['GeoTIFF', 'HDF', 'HDF4', 'HDF5', 'NetCDF', 'PNG', 'JPEG'],
    'tabular': ['CSV', 'Excel', 'TSV', 'JSON'],
    'archive': ['ZIP'],
    'document': ['PDF', 'Text', 'XML'],
}

# Format descriptions for tooltips
FORMAT_DESCRIPTIONS = {
    'JSON': 'JavaScript Object Notation - structured data format',
    'CSV': 'Comma-Separated Values - tabular data format',
    'ZIP': 'Compressed archive containing multiple files',
    'Shapefile': 'Esri Shapefile - industry standard vector format',
    'GeoJSON': 'Geographic JSON - web-friendly vector format',
    'GML': 'Geography Markup Language - XML-based vector format',
    'GeoTIFF': 'Geographic Tagged Image File Format - geospatial raster format',
    'PNG': 'Portable Network Graphics - raster image format',
    'JPEG': 'Joint Photographic Experts Group - compressed image format',
    'KML': 'Keyhole Markup Language - Google Earth compatible format',
    'KMZ': 'Compressed KML file',
    'HDF': 'Hierarchical Data Format - scientific data format',
    'HDF4': 'HDF version 4 - scientific data format',
    'HDF5': 'HDF version 5 - scientific data format',
    'NetCDF': 'Network Common Data Form - scientific data format',
    'Excel': 'Microsoft Excel spreadsheet format',
    'Text': 'Plain text file',
    'TSV': 'Tab-Separated Values - tabular data format',
    'XML': 'eXtensible Markup Language - structured document format',
    'PDF': 'Portable Document Format',
    'Geodatabase': 'Esri Geodatabase - comprehensive geospatial database',
    'MapInfo TAB': 'MapInfo native vector format',
}


def standardise_format_name(format_input):
    """
    Convert a format string (MIME type, file extension, or format name)
    to a standardised user-friendly format name.

    Args:
        format_input (str): Input format string (e.g., 'application/json', 'csv', 'JSON')

    Returns:
        str: Standardised format name (e.g., 'JSON', 'CSV', 'Shapefile')
    """
    if not format_input:
        return 'Unknown'

    # Clean the input
    format_clean = format_input.strip()

    # Direct lookup
    if format_clean in FORMAT_DISPLAY_NAMES:
        return FORMAT_DISPLAY_NAMES[format_clean]

    # Case-insensitive lookup
    format_lower = format_clean.lower()
    for key, value in FORMAT_DISPLAY_NAMES.items():
        if key.lower() == format_lower:
            return value

    # If no match found, return cleaned input with proper capitalisation
    return format_clean.upper() if len(format_clean) <= 4 else format_clean.title()


def standardise_format_list(format_list):
    """
    Convert a list of format strings to standardised format names.

    Args:
        format_list (list): List of format strings

    Returns:
        list: List of standardised format names, with duplicates removed
    """
    if not format_list:
        return []

    standardised = []
    seen = set()

    for fmt in format_list:
        standard_name = standardise_format_name(fmt)
        if standard_name not in seen:
            standardised.append(standard_name)
            seen.add(standard_name)

    return standardised


def get_format_category(format_name):
    """
    Get the category for a format name.

    Args:
        format_name (str): Standardised format name

    Returns:
        str: Category name ('vector', 'raster', 'tabular', 'archive', 'document', 'other')
    """
    standard_name = standardise_format_name(format_name)

    for category, formats in FORMAT_CATEGORIES.items():
        if standard_name in formats:
            return category

    return 'other'


def get_format_description(format_name):
    """
    Get a user-friendly description for a format.

    Args:
        format_name (str): Standardised format name

    Returns:
        str: Format description for tooltips/help text
    """
    standard_name = standardise_format_name(format_name)
    return FORMAT_DESCRIPTIONS.get(standard_name, f'{standard_name} format')


def group_formats_by_category(format_list):
    """
    Group a list of formats by their categories.

    Args:
        format_list (list): List of format strings

    Returns:
        dict: Dictionary with categories as keys and lists of formats as values
    """
    standardised = standardise_format_list(format_list)
    grouped = {}

    for fmt in standardised:
        category = get_format_category(fmt)
        if category not in grouped:
            grouped[category] = []
        grouped[category].append(fmt)

    return grouped