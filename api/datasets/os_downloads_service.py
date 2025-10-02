"""
Ordnance Survey Downloads API Integration Service

This service provides integration with the OS Downloads API for both OpenData and Premium data packages.
It supports geographic area filtering using National Grid squares and handles authentication for premium data.

Key Features:
- OpenData downloads (no authentication required)
- Premium data packages (OAuth2/API key required)
- Geographic filtering by National Grid squares
- Format filtering and file metadata retrieval
- Direct download URL generation

API Documentation: https://docs.os.uk/os-apis/accessing-os-apis/os-downloads-api/
"""

import requests
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import re

logger = logging.getLogger(__name__)


class OSDownloadsAPIError(Exception):
    """Custom exception for OS Downloads API errors"""
    pass


class DataPackageSupplyType(Enum):
    """Supply types for OS Data Packages"""
    FULL = "FULL"
    UPDATE = "UPDATE"
    CHANGE_ONLY = "CHANGE_ONLY"


@dataclass
class OSProduct:
    """Represents an OS OpenData product"""
    id: str
    name: str
    description: List[str]
    version: str
    areas: List[str]
    formats: List[Dict[str, str]]
    downloads_url: str
    image_count: int = 0
    thumbnail_template: Optional[str] = None


@dataclass
class OSDownloadItem:
    """Represents a downloadable file from OS API"""
    url: str
    filename: str
    size: int
    md5: str
    area: str
    format: str
    subformat: Optional[str] = None


@dataclass
class OSDataPackage:
    """Represents an OS Premium Data Package"""
    id: str
    name: str
    created_on: str
    product_id: str
    product_name: str
    versions: List[Dict]


@dataclass
class OSDataPackageVersion:
    """Represents a specific version of an OS Data Package"""
    id: str
    url: str
    created_on: str
    reason: str
    supply_type: DataPackageSupplyType
    product_version: str
    format: str


class OSDownloadsService:
    """Service for interacting with OS Downloads API"""
    
    BASE_URL = "https://api.os.uk/downloads/v1"
    
    # National Grid 100km squares covering Great Britain
    NATIONAL_GRID_SQUARES = {
        # Scotland & Northern England
        'HP', 'HT', 'HU', 'HW', 'HX', 'HY', 'HZ',
        'NA', 'NB', 'NC', 'ND', 'NF', 'NG', 'NH', 'NJ', 'NK', 'NL', 'NM', 'NN', 'NO', 'NR', 'NS', 'NT', 'NU', 'NW', 'NX', 'NY', 'NZ',
        
        # England & Wales  
        'SE', 'SH', 'SJ', 'SK', 'SM', 'SN', 'SO', 'SP', 'SQ', 'SR', 'SS', 'ST', 'SU', 'SV', 'SW', 'SX', 'SY', 'SZ',
        'TA', 'TF', 'TG', 'TL', 'TM', 'TQ', 'TR', 'TV'
    }
    
    def __init__(self, api_key: Optional[str] = None, oauth_token: Optional[str] = None):
        """
        Initialize the OS Downloads Service
        
        Args:
            api_key: OS Data Hub API key for premium data packages
            oauth_token: OAuth2 token for premium data packages
        """
        self.api_key = api_key
        self.oauth_token = oauth_token
        self.session = requests.Session()
        
        if oauth_token:
            self.session.headers.update({"Authorization": f"Bearer {oauth_token}"})
        elif api_key:
            self.session.headers.update({"key": api_key})
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, auth_required: bool = False) -> Dict:
        """
        Make HTTP request to OS Downloads API
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            auth_required: Whether authentication is required
            
        Returns:
            JSON response data
            
        Raises:
            OSDownloadsAPIError: If request fails
        """
        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"
        
        try:
            if auth_required and not (self.api_key or self.oauth_token):
                raise OSDownloadsAPIError("Authentication required for this endpoint")
            
            response = self.session.get(url, params=params or {})
            response.raise_for_status()
            
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            if response.status_code == 401:
                raise OSDownloadsAPIError("Authentication failed - invalid API key or OAuth token")
            elif response.status_code == 404:
                raise OSDownloadsAPIError("Resource not found")
            else:
                raise OSDownloadsAPIError(f"HTTP {response.status_code}: {str(e)}")
        except requests.exceptions.RequestException as e:
            raise OSDownloadsAPIError(f"Request failed: {str(e)}")
    
    # OpenData Methods (No Authentication Required)
    
    def get_opendata_products(self, expanded: bool = True) -> List[OSProduct]:
        """
        Get list of available OS OpenData products
        
        Args:
            expanded: Whether to return full product details
            
        Returns:
            List of OS OpenData products
        """
        params = {"expanded": "true"} if expanded else {}
        data = self._make_request("/products", params)
        
        products = []
        for item in data:
            products.append(OSProduct(
                id=item.get("id", ""),
                name=item.get("name", ""),
                description=item.get("description", []),
                version=item.get("version", ""),
                areas=item.get("areas", []),
                formats=item.get("formats", []),
                downloads_url=item.get("downloadsUrl", ""),
                image_count=item.get("imageCount", 0),
                thumbnail_template=item.get("imageTemplate")
            ))
        
        return products
    
    def get_opendata_product_details(self, product_id: str) -> OSProduct:
        """
        Get detailed information about a specific OS OpenData product
        
        Args:
            product_id: Unique identifier for the product
            
        Returns:
            Detailed product information
        """
        data = self._make_request(f"/products/{product_id}")
        
        return OSProduct(
            id=data.get("id", ""),
            name=data.get("name", ""),
            description=data.get("description", []),
            version=data.get("version", ""),
            areas=data.get("areas", []),
            formats=data.get("formats", []),
            downloads_url=data.get("downloadsUrl", ""),
            image_count=data.get("imageCount", 0),
            thumbnail_template=data.get("imageTemplate")
        )
    
    def get_opendata_downloads(
        self, 
        product_id: str, 
        areas: Optional[List[str]] = None,
        format_filter: Optional[str] = None,
        subformat_filter: Optional[str] = None,
        filename_filter: Optional[str] = None
    ) -> List[OSDownloadItem]:
        """
        Get download information for OS OpenData product
        
        Args:
            product_id: Unique identifier for the product
            areas: List of National Grid squares to filter by (e.g., ['HP', 'HT'])
            format_filter: Format to filter by (e.g., 'ESRI® Shapefile')
            subformat_filter: Subformat to filter by
            filename_filter: Filename pattern to filter by
            
        Returns:
            List of available downloads
        """
        params = {}
        
        if areas:
            # Validate area codes
            invalid_areas = set(areas) - self.NATIONAL_GRID_SQUARES - {'GB'}
            if invalid_areas:
                raise OSDownloadsAPIError(f"Invalid area codes: {invalid_areas}")
            params["area"] = areas
        
        if format_filter:
            params["format"] = format_filter
        if subformat_filter:
            params["subformat"] = subformat_filter
        if filename_filter:
            params["fileName"] = filename_filter
        
        data = self._make_request(f"/products/{product_id}/downloads", params)
        
        downloads = []
        for item in data:
            downloads.append(OSDownloadItem(
                url=item.get("url", ""),
                filename=item.get("fileName", ""),
                size=item.get("size", 0),
                md5=item.get("md5", ""),
                area=item.get("area", ""),
                format=item.get("format", ""),
                subformat=item.get("subformat")
            ))
        
        return downloads
    
    def get_opendata_download_direct_url(
        self,
        product_id: str,
        area: str,
        format_filter: Optional[str] = None
    ) -> Optional[str]:
        """
        Get direct download URL for a specific area and format (if only one match)
        
        Args:
            product_id: Unique identifier for the product
            area: National Grid square (e.g., 'HP', 'HT', 'GB')
            format_filter: Format to filter by
            
        Returns:
            Direct download URL or None if multiple matches
        """
        params = {"area": area, "redirect": "true"}
        if format_filter:
            params["format"] = format_filter
        
        try:
            # This endpoint returns 307 redirect if exactly one match
            url = f"{self.BASE_URL}/products/{product_id}/downloads"
            response = self.session.get(url, params=params, allow_redirects=False)
            
            if response.status_code == 307:
                return response.headers.get("Location")
            else:
                # Multiple matches, return None
                return None
                
        except requests.exceptions.RequestException:
            return None
    
    def get_opendata_product_image(self, product_id: str, image_index: int = 0, large: bool = False) -> Optional[str]:
        """
        Get product thumbnail image URL
        
        Args:
            product_id: Unique identifier for the product
            image_index: Index of the image (0 to imageCount-1)
            large: Whether to get larger image version
            
        Returns:
            Image URL or None if not available
        """
        params = {"large": "true"} if large else {}
        
        try:
            url = f"{self.BASE_URL}/products/{product_id}/images/{image_index}"
            response = self.session.get(url, params=params, allow_redirects=False)
            
            if response.status_code == 307:
                return response.headers.get("Location")
            else:
                return None
                
        except requests.exceptions.RequestException:
            return None
    
    # Premium Data Package Methods (Authentication Required)
    
    def get_data_packages(self) -> List[OSDataPackage]:
        """
        Get list of available OS Data Packages (Premium)
        
        Returns:
            List of data packages
            
        Raises:
            OSDownloadsAPIError: If authentication fails
        """
        data = self._make_request("/dataPackages", auth_required=True)
        
        packages = []
        for item in data:
            packages.append(OSDataPackage(
                id=item.get("id", ""),
                name=item.get("name", ""),
                created_on=item.get("createdOn", ""),
                product_id=item.get("productId", ""),
                product_name=item.get("productName", ""),
                versions=item.get("versions", [])
            ))
        
        return packages
    
    def get_data_package(self, package_id: str) -> OSDataPackage:
        """
        Get specific data package details
        
        Args:
            package_id: Unique identifier for the data package
            
        Returns:
            Data package information
        """
        data = self._make_request(f"/dataPackages/{package_id}", auth_required=True)
        
        return OSDataPackage(
            id=data.get("id", ""),
            name=data.get("name", ""),
            created_on=data.get("createdOn", ""),
            product_id=data.get("productId", ""),
            product_name=data.get("productName", ""),
            versions=data.get("versions", [])
        )
    
    def get_data_package_versions(self, package_id: str) -> List[OSDataPackageVersion]:
        """
        Get versions for a specific data package
        
        Args:
            package_id: Unique identifier for the data package
            
        Returns:
            List of package versions
        """
        data = self._make_request(f"/dataPackages/{package_id}/versions", auth_required=True)
        
        versions = []
        for item in data:
            versions.append(OSDataPackageVersion(
                id=item.get("id", ""),
                url=item.get("url", ""),
                created_on=item.get("createdOn", ""),
                reason=item.get("reason", ""),
                supply_type=DataPackageSupplyType(item.get("supplyType", "FULL")),
                product_version=item.get("productVersion", ""),
                format=item.get("format", "")
            ))
        
        return versions
    
    def get_data_package_version(self, package_id: str, version_id: str = "latest") -> OSDataPackageVersion:
        """
        Get specific version of a data package
        
        Args:
            package_id: Unique identifier for the data package
            version_id: Version ID or 'latest' for most recent version
            
        Returns:
            Package version information
        """
        data = self._make_request(f"/dataPackages/{package_id}/versions/{version_id}", auth_required=True)
        
        return OSDataPackageVersion(
            id=data.get("id", ""),
            url=data.get("url", ""),
            created_on=data.get("createdOn", ""),
            reason=data.get("reason", ""),
            supply_type=DataPackageSupplyType(data.get("supplyType", "FULL")),
            product_version=data.get("productVersion", ""),
            format=data.get("format", "")
        )
    
    def get_data_package_download_url(self, package_id: str, version_id: str, filename: str) -> Optional[str]:
        """
        Get direct download URL for data package file
        
        Args:
            package_id: Unique identifier for the data package
            version_id: Version ID
            filename: Name of file to download
            
        Returns:
            Download URL or None if not found
        """
        params = {"fileName": filename}
        
        try:
            url = f"{self.BASE_URL}/dataPackages/{package_id}/versions/{version_id}/downloads"
            response = self.session.get(url, params=params, auth_required=True, allow_redirects=False)
            
            if response.status_code == 307:
                return response.headers.get("Location")
            else:
                return None
                
        except requests.exceptions.RequestException:
            return None
    
    # Geographic Utility Methods
    
    @staticmethod
    def convert_bounds_to_grid_squares(north: float, south: float, east: float, west: float) -> List[str]:
        """
        Convert geographic bounds to National Grid squares
        
        Args:
            north: Northern boundary (WGS84 latitude)
            south: Southern boundary (WGS84 latitude)  
            east: Eastern boundary (WGS84 longitude)
            west: Western boundary (WGS84 longitude)
            
        Returns:
            List of National Grid square codes that intersect the bounds
            
        Note:
            This is a simplified implementation. For production use,
            consider using pyproj for accurate coordinate transformations.
        """
        # Simplified mapping - in production, use proper coordinate transformation
        grid_squares = []
        
        # Rough mapping of lat/lon to grid squares (simplified)
        # This would need proper British National Grid coordinate transformation
        
        # Scotland
        if north > 55.0:
            if west < -4.0:
                grid_squares.extend(['HP', 'HT', 'HU'])
            else:
                grid_squares.extend(['NK', 'NL', 'NO'])
        
        # Northern England  
        if south < 55.0 and north > 53.0:
            if west < -2.0:
                grid_squares.extend(['NX', 'NY', 'NZ'])
            else:
                grid_squares.extend(['SE', 'TA'])
        
        # Central England
        if south < 53.0 and north > 51.0:
            grid_squares.extend(['SK', 'SP', 'TL', 'TM'])
        
        # Southern England
        if south < 51.0:
            grid_squares.extend(['SU', 'SZ', 'TQ', 'TR'])
        
        # Remove duplicates and validate
        valid_squares = list(set(grid_squares) & OSDownloadsService.NATIONAL_GRID_SQUARES)
        
        return valid_squares or ['GB']  # Fallback to full GB if no specific squares
    
    @staticmethod
    def validate_area_codes(areas: List[str]) -> Tuple[List[str], List[str]]:
        """
        Validate area codes against supported National Grid squares
        
        Args:
            areas: List of area codes to validate
            
        Returns:
            Tuple of (valid_areas, invalid_areas)
        """
        area_set = set(areas)
        valid_areas = list(area_set & (OSDownloadsService.NATIONAL_GRID_SQUARES | {'GB'}))
        invalid_areas = list(area_set - (OSDownloadsService.NATIONAL_GRID_SQUARES | {'GB'}))
        
        return valid_areas, invalid_areas


# Usage Examples and Testing (for development)
def example_usage():
    """Example usage of the OS Downloads Service"""
    
    # OpenData usage (no authentication)
    service = OSDownloadsService()
    
    # Get available products
    products = service.get_opendata_products()
    print(f"Found {len(products)} OpenData products")
    
    # Get downloads for specific area
    downloads = service.get_opendata_downloads(
        product_id="OpenNames",
        areas=["HP", "HT"],
        format_filter="ESRI® Shapefile"
    )
    
    for download in downloads:
        print(f"File: {download.filename} ({download.size} bytes) - Area: {download.area}")
    
    # Premium usage (requires authentication)
    premium_service = OSDownloadsService(api_key="your-api-key-here")
    
    try:
        packages = premium_service.get_data_packages()
        print(f"Found {len(packages)} data packages")
    except OSDownloadsAPIError as e:
        print(f"Premium access failed: {e}")


if __name__ == "__main__":
    example_usage()