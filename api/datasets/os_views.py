from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
import logging
from .os_downloads_service import OSDownloadsService

logger = logging.getLogger(__name__)

# Initialize OS Downloads service
os_service = OSDownloadsService()

@api_view(['GET'])
@permission_classes([AllowAny])
def opendata_products(request):
    """
    Get available OS OpenData products (no authentication required)
    """
    try:
        products = os_service.get_opendata_products()
        
        # Convert dataclasses to dictionaries for JSON serialization
        products_data = []
        for product in products:
            products_data.append({
                'id': product.id,
                'name': product.name,
                'description': product.description,
                'version': product.version,
                'areas': product.areas,
                'formats': product.formats,
                'downloads_url': product.downloads_url,
                'image_count': product.image_count,
                'thumbnail_template': product.thumbnail_template
            })
        
        return Response({
            'success': True,
            'data': products_data,
            'message': f'Found {len(products_data)} OpenData products'
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"Error fetching OpenData products: {str(e)}")
        return Response({
            'success': False,
            'error': 'Failed to fetch OpenData products',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([AllowAny])
def opendata_downloads(request, product_id):
    """
    Get download links for a specific OS OpenData product
    """
    try:
        downloads = os_service.get_opendata_downloads(product_id)
        
        # Convert dataclasses to dictionaries for JSON serialization
        downloads_data = []
        for download in downloads:
            downloads_data.append({
                'url': download.url,
                'filename': download.filename,
                'size': download.size,
                'md5': download.md5,
                'area': download.area,
                'format': download.format,
                'subformat': download.subformat
            })
        
        return Response({
            'success': True,
            'data': downloads_data,
            'product_id': product_id,
            'message': f'Found {len(downloads_data)} download options'
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"Error fetching downloads for product {product_id}: {str(e)}")
        return Response({
            'success': False,
            'error': f'Failed to fetch downloads for product {product_id}',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([AllowAny])
def opendata_area_downloads(request):
    """
    Get OS OpenData downloads for a specific geographic area
    Expects: {"bbox": [west, south, east, north]} in WGS84
    """
    try:
        bbox = request.data.get('bbox')
        if not bbox or len(bbox) != 4:
            return Response({
                'success': False,
                'error': 'Invalid bounding box',
                'message': 'Bounding box must be array of 4 coordinates [west, south, east, north]'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Convert bbox to National Grid squares
        west, south, east, north = bbox
        grid_squares = OSDownloadsService.convert_bounds_to_grid_squares(north, south, east, west)
        
        # Get available products
        products = os_service.get_opendata_products()
        
        # Filter products that have data for this area
        area_products = []
        for product in products:
            # Get downloads for this product
            downloads = os_service.get_opendata_downloads(product.id)
            
            # Filter downloads by National Grid squares
            area_downloads = []
            for download in downloads:
                download_grid = download.area.upper()
                if any(grid in download_grid for grid in grid_squares):
                    area_downloads.append({
                        'url': download.url,
                        'filename': download.filename,
                        'size': download.size,
                        'md5': download.md5,
                        'area': download.area,
                        'format': download.format,
                        'subformat': download.subformat
                    })
            
            if area_downloads:
                area_products.append({
                    'id': product.id,
                    'name': product.name,
                    'description': product.description,
                    'version': product.version,
                    'areas': product.areas,
                    'formats': product.formats,
                    'downloads_url': product.downloads_url,
                    'image_count': product.image_count,
                    'thumbnail_template': product.thumbnail_template,
                    'downloads': area_downloads,
                    'grid_squares': grid_squares
                })
        
        return Response({
            'success': True,
            'data': area_products,
            'grid_squares': grid_squares,
            'bbox': bbox,
            'message': f'Found {len(area_products)} products with data for this area'
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"Error fetching area downloads: {str(e)}")
        return Response({
            'success': False,
            'error': 'Failed to fetch area downloads',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([AllowAny])
def national_grid_squares(request):
    """
    Get National Grid squares for a bounding box
    Query params: west, south, east, north (WGS84 coordinates)
    """
    try:
        west = float(request.GET.get('west', 0))
        south = float(request.GET.get('south', 0))
        east = float(request.GET.get('east', 0))
        north = float(request.GET.get('north', 0))
        
        bbox = [west, south, east, north]
        grid_squares = OSDownloadsService.convert_bounds_to_grid_squares(north, south, east, west)
        
        return Response({
            'success': True,
            'bbox': bbox,
            'grid_squares': grid_squares,
            'message': f'Area covers {len(grid_squares)} National Grid squares'
        }, status=status.HTTP_200_OK)
    
    except ValueError as e:
        return Response({
            'success': False,
            'error': 'Invalid coordinates',
            'message': 'All coordinate parameters must be valid numbers'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    except Exception as e:
        logger.error(f"Error converting to National Grid: {str(e)}")
        return Response({
            'success': False,
            'error': 'Failed to convert coordinates',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint for OS Downloads integration
    """
    try:
        # Test basic service functionality
        products = os_service.get_opendata_products()
        
        return Response({
            'success': True,
            'service': 'OS Downloads OpenData',
            'status': 'healthy',
            'products_available': len(products),
            'message': 'OS Downloads service is operational'
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"OS Downloads health check failed: {str(e)}")
        return Response({
            'success': False,
            'service': 'OS Downloads OpenData', 
            'status': 'unhealthy',
            'error': str(e),
            'message': 'OS Downloads service is experiencing issues'
        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)