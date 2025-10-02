import React, { useState, useEffect } from 'react';
import { useTheme } from '../contexts/ThemeContext';
import FullScreenDownloadModal from './FullScreenDownloadModal';
import OSDownloadInterface from './OSDownloadInterface';
import { trackDatasetDownload } from '../utils/downloadTracking';
import './OSDownloads.css';

const OSDownloads = ({ bounds, searchResults = [], selectedFilters = {}, isMobile = false, focusDataset = null }) => {
  const { theme } = useTheme();
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [currentModalBounds, setCurrentModalBounds] = useState(null);

  const searchAreaDownloads = async (searchBounds = bounds) => {
    if (!searchBounds) return;
    
    setLoading(true);
    setError(null);
    
    try {
      // Ensure we have a proper bounds array [west, south, east, north]
      let bboxArray;
      if (Array.isArray(searchBounds)) {
        bboxArray = searchBounds;
      } else if (searchBounds && typeof searchBounds === 'object') {
        // Handle different bounds object structures
        if (searchBounds.west !== undefined) {
          // {west, south, east, north} format
          bboxArray = [searchBounds.west, searchBounds.south, searchBounds.east, searchBounds.north];
        } else if (searchBounds._southWest && searchBounds._northEast) {
          // Leaflet LatLngBounds format
          bboxArray = [
            searchBounds._southWest.lng,
            searchBounds._southWest.lat,
            searchBounds._northEast.lng,
            searchBounds._northEast.lat
          ];
        } else if (searchBounds.southWest && searchBounds.northEast) {
          // MapLibre bounds format: {southWest: [lng, lat], northEast: [lng, lat]}
          bboxArray = [
            searchBounds.southWest[0], // west (lng)
            searchBounds.southWest[1], // south (lat)
            searchBounds.northEast[0], // east (lng)
            searchBounds.northEast[1]  // north (lat)
          ];
        } else if (searchBounds.north !== undefined && searchBounds.south !== undefined &&
                   searchBounds.east !== undefined && searchBounds.west !== undefined) {
          // Alternative {north, south, east, west} format
          bboxArray = [searchBounds.west, searchBounds.south, searchBounds.east, searchBounds.north];
        } else {
          console.error('Unknown bounds format. Available properties:', Object.keys(searchBounds));
          console.error('searchBounds object:', searchBounds);
          throw new Error('Invalid bounds format');
        }
      } else {
        console.error('Invalid searchBounds:', searchBounds);
        throw new Error('Invalid bounds provided');
      }
      
      const response = await fetch('/api/os/opendata/area-downloads/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          bbox: bboxArray
        })
      });
      
      const data = await response.json();

      if (data.success) {
        let filteredProducts = data.data;

        // If viewing a specific OS dataset, filter to show only relevant products
        if (focusDataset) {
          filteredProducts = filterProductsForDataset(data.data, focusDataset);
        }

        setProducts(filteredProducts);
        setShowModal(true);
        setCurrentModalBounds(bboxArray);
      } else {
        setError(data.message || 'Failed to fetch OS downloads');
      }
    } catch (err) {
      setError('Error connecting to OS Downloads service');
      console.error('OS Downloads error:', err);
    } finally {
      setLoading(false);
    }
  };

  // Update downloads when bounds change while modal is open
  useEffect(() => {
    if (showModal && bounds && currentModalBounds) {
      // Check if bounds have changed significantly (avoid minor pan updates)
      const boundsChanged = Math.abs(bounds[0] - currentModalBounds[0]) > 0.01 ||
                           Math.abs(bounds[1] - currentModalBounds[1]) > 0.01 ||
                           Math.abs(bounds[2] - currentModalBounds[2]) > 0.01 ||
                           Math.abs(bounds[3] - currentModalBounds[3]) > 0.01;
      
      if (boundsChanged) {
        // Debounce the update to avoid too many API calls
        const timeoutId = setTimeout(() => {
          searchAreaDownloads(bounds);
        }, 1000);
        
        return () => clearTimeout(timeoutId);
      }
    }
  }, [bounds, showModal, currentModalBounds]);

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const downloadFile = async (url, filename) => {
    // If there's a focus dataset, track the download for analytics
    if (focusDataset && focusDataset.id) {
      try {
        await trackDatasetDownload(focusDataset.id);
      } catch (error) {
        // Don't block the download if tracking fails
        console.warn('Failed to track OS download for dataset:', focusDataset.id, error);
      }
    }

    // Open in new tab - the OS API will redirect to the actual file
    window.open(url, '_blank');
  };

  const downloadAllFiles = () => {
    // Collect all download URLs from current products
    const allDownloads = [];
    products.forEach(product => {
      product.downloads.forEach(download => {
        allDownloads.push({
          url: download.url,
          filename: download.filename
        });
      });
    });

    // Download each file (browsers will handle concurrent downloads)
    allDownloads.forEach((download, index) => {
      // Stagger downloads slightly to avoid overwhelming the browser
      setTimeout(() => {
        downloadFile(download.url, download.filename);
      }, index * 200);
    });
  };

  // Handle closing modal
  const handleCloseModal = () => {
    setShowModal(false);
    setCurrentModalBounds(null);
  };

  // Handle viewing all products (switch from focused to all products)
  const handleViewAllProducts = async () => {
    if (!bounds) return;

    setLoading(true);
    try {
      // Fetch all products without filtering
      const response = await fetch('/api/os/opendata/area-downloads/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          bbox: bounds.southWest && bounds.northEast ? [
            bounds.southWest[0], bounds.southWest[1],
            bounds.northEast[0], bounds.northEast[1]
          ] : bounds
        })
      });

      const data = await response.json();

      if (data.success) {
        setProducts(data.data); // Show all products
      }
    } catch (error) {
      console.error('Error fetching all products:', error);
    } finally {
      setLoading(false);
    }
  };

  // Filter products to match the current dataset being viewed
  const filterProductsForDataset = (allProducts, dataset) => {
    if (!dataset || !dataset.title) return allProducts;

    // Create mapping between common dataset names and OS product names
    const datasetMappings = {
      'os open map - local': ['OpenMapLocal'],
      'os openmap - local': ['OpenMapLocal'],
      'openmap local': ['OpenMapLocal'],
      'open map local': ['OpenMapLocal'],
      'os open greenspace': ['OpenGreenspace'],
      'open greenspace': ['OpenGreenspace'],
      'os open toid': ['OpenTOID'],
      'open toid': ['OpenTOID'],
      'os vectormap district': ['VectorMapDistrict'],
      'vectormap district': ['VectorMapDistrict'],
      'os open roads': ['OpenRoads'],
      'open roads': ['OpenRoads'],
      'os open rivers': ['OpenRivers'],
      'open rivers': ['OpenRivers'],
      'os open names': ['OpenNames'],
      'open names': ['OpenNames'],
      'boundary line': ['BoundaryLine'],
      'boundary-line': ['BoundaryLine'],
      'os terrain 50': ['Terrain50'],
      'terrain 50': ['Terrain50'],
      'os open zoomstack': ['OpenZoomstack'],
      'open zoomstack': ['OpenZoomstack']
    };

    const datasetTitle = dataset.title.toLowerCase();
    const matchingProductIds = datasetMappings[datasetTitle];

    if (matchingProductIds) {
      // Find exact matches first
      const exactMatches = allProducts.filter(product =>
        matchingProductIds.includes(product.id)
      );

      if (exactMatches.length > 0) {
        return exactMatches;
      }
    }

    // Fallback: fuzzy match based on title words
    const titleWords = datasetTitle.split(/\s+/).filter(word =>
      word.length > 2 && !['the', 'and', 'for', 'with'].includes(word)
    );

    const matches = allProducts.filter(product => {
      const productName = product.name.toLowerCase();
      return titleWords.some(word => productName.includes(word));
    });

    return matches.length > 0 ? matches : allProducts;
  };

  // Download all area products
  const downloadAllProducts = async () => {
    if (!bounds) return;

    setLoading(true);
    try {
      // Fetch all products without filtering
      const response = await fetch('/api/os/opendata/area-downloads/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          bbox: bounds.southWest && bounds.northEast ? [
            bounds.southWest[0], bounds.southWest[1],
            bounds.northEast[0], bounds.northEast[1]
          ] : bounds
        })
      });

      const data = await response.json();

      if (data.success) {
        setProducts(data.data); // Show all products
      }
    } catch (error) {
      console.error('Error fetching all products:', error);
    } finally {
      setLoading(false);
    }
  };

  // Check if we should show the OS Downloads button
  const hasOSData = searchResults.some(result =>
    result.data_source?.name === 'Ordnance Survey' ||
    result.source === 'Ordnance Survey' ||
    result.data_source?.name?.includes('OS') ||
    result.source?.includes('OS')
  );

  const hasOSFilter = selectedFilters.source?.includes('Ordnance Survey') ||
                      selectedFilters.data_source?.includes('Ordnance Survey') ||
                      selectedFilters.source?.some(s => s.includes('OS')) ||
                      selectedFilters.data_source?.some(s => s.includes('OS'));


  // Don't show the button if no OS data is present and no OS filter is selected
  if (!hasOSData && !hasOSFilter) {
    return null;
  }

  // Count total datasets from products
  const totalDatasets = products.reduce((total, product) => total + product.downloads.length, 0);

  const getButtonText = () => {
    if (loading) {
      return 'Searching...';
    }
    if (focusDataset) {
      if (products.length > 0 && totalDatasets > 0) {
        return `Download ${focusDataset.title} (${totalDatasets} files)`;
      }
      return `Download ${focusDataset.title}`;
    }
    if (products.length > 0 && totalDatasets > 0) {
      return `Download OS Data (${totalDatasets} datasets available)`;
    }
    return 'Download OS Data';
  };

  return (
    <div className="os-downloads">
      <button 
        className={`os-download-btn ${isMobile ? 'mobile' : ''}`}
        onClick={() => searchAreaDownloads(bounds)}
        disabled={!bounds || loading}
        title="Download OS OpenData for current map area"
      >
        {isMobile && !loading && products.length === 0 && '📥 '}
        {getButtonText()}
      </button>

      {error && (
        <div className="os-error">
          <p>Error: {error}</p>
        </div>
      )}

      {/* Full-Screen Modal */}
      <FullScreenDownloadModal
        isOpen={showModal}
        onClose={handleCloseModal}
        title={focusDataset ? `${focusDataset.title} Downloads` : 'OS OpenData Downloads'}
      >
        <OSDownloadInterface
          products={products}
          loading={loading}
          focusDataset={focusDataset}
          totalDatasets={totalDatasets}
          currentBounds={currentModalBounds}
          onDownloadAll={downloadAllFiles}
          onDownloadFile={downloadFile}
          onViewAllProducts={handleViewAllProducts}
        />
      </FullScreenDownloadModal>
    </div>
  );
};

export default OSDownloads;