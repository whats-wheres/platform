import React, { useState, useEffect } from 'react';
import { useTheme } from '../contexts/ThemeContext';
import FullScreenDownloadModal from './FullScreenDownloadModal';
import OSMDownloadInterface from './OSMDownloadInterface';
import './OSMDownloads.css';

const OSMDownloads = ({ bounds, searchResults = [], selectedFilters = {}, isMobile = false }) => {
  const { theme } = useTheme();
  const [showModal, setShowModal] = useState(false);
  const [currentBounds, setCurrentBounds] = useState(null);
  const [downloadOptions, setDownloadOptions] = useState([]);

  // Parse bounds into proper format
  const parseBounds = (searchBounds) => {
    if (!searchBounds) return null;
    
    let bboxArray;
    if (Array.isArray(searchBounds)) {
      bboxArray = searchBounds;
    } else if (searchBounds && typeof searchBounds === 'object') {
      if (searchBounds.west !== undefined) {
        bboxArray = [searchBounds.west, searchBounds.south, searchBounds.east, searchBounds.north];
      } else if (searchBounds._southWest && searchBounds._northEast) {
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
        bboxArray = [searchBounds.west, searchBounds.south, searchBounds.east, searchBounds.north];
      }
    }
    
    return bboxArray || null;
  };

  // Calculate area size to determine best download method
  const calculateAreaSize = (bounds) => {
    if (!bounds || bounds.length !== 4) return 'small';
    
    const [west, south, east, north] = bounds;
    const width = Math.abs(east - west);
    const height = Math.abs(north - south);
    const area = width * height;
    
    // Rough categorisation based on degrees squared
    if (area > 100) return 'large'; // Country/continent level
    if (area > 10) return 'medium'; // Region level
    return 'small'; // City/local level
  };

  // Generate download options based on area size
  const generateDownloadOptions = (bounds) => {
    if (!bounds) return [];
    
    const [west, south, east, north] = bounds;
    const areaSize = calculateAreaSize(bounds);
    const options = [];

    // OpenStreetMap Export (for small areas only)
    if (areaSize === 'small') {
      options.push({
        name: 'OpenStreetMap Export',
        description: 'Direct export from OpenStreetMap (max ~50MB)',
        url: `https://www.openstreetmap.org/export#map=10/${(south + north) / 2}/${(west + east) / 2}&bbox=${west},${south},${east},${north}`,
        format: 'OSM XML',
        recommended: true,
        external: true
      });
    }

    // Overpass API (for small to medium areas)
    if (areaSize === 'small' || areaSize === 'medium') {
      const overpassQuery = `[out:xml][timeout:25];(node(${south},${west},${north},${east});way(${south},${west},${north},${east});relation(${south},${west},${north},${east}););out body;>;out skel qt;`;
      const encodedQuery = encodeURIComponent(overpassQuery);
      
      options.push({
        name: 'Overpass Turbo',
        description: 'Query-based export with filtering options',
        url: `https://overpass-turbo.eu/?Q=${encodedQuery}&R`,
        format: 'Multiple formats',
        recommended: areaSize === 'small',
        external: true
      });
    }

    // Geofabrik (for regions/countries)
    options.push({
      name: 'Geofabrik Downloads',
      description: 'Pre-generated regional extracts (updated daily)',
      url: 'https://download.geofabrik.de/',
      format: 'PBF, Shapefiles',
      note: 'Browse to find your region',
      recommended: areaSize === 'large',
      external: true
    });

    // BBBike Extract Service
    options.push({
      name: 'BBBike Extract Service',
      description: 'Custom area extraction service',
      url: `https://extract.bbbike.org/?sw_lng=${west}&sw_lat=${south}&ne_lng=${east}&ne_lat=${north}`,
      format: 'Multiple formats',
      note: 'Request custom extract for your area',
      external: true
    });

    // Planet OSM (for very large areas)
    if (areaSize === 'large') {
      options.push({
        name: 'Planet OSM',
        description: 'Complete planet file or continental extracts',
        url: 'https://planet.openstreetmap.org/',
        format: 'PBF',
        note: 'Very large files (50GB+)',
        external: true
      });
    }

    // HOT Export Tool (for humanitarian use)
    options.push({
      name: 'HOT Export Tool',
      description: 'Humanitarian OpenStreetMap Team export tool',
      url: `https://export.hotosm.org/v3/exports/new/describe?bbox=${west},${south},${east},${north}`,
      format: 'Multiple formats',
      note: 'Requires account',
      external: true
    });

    return options;
  };

  const handleShowOptions = () => {
    const bbox = parseBounds(bounds);
    if (bbox) {
      setCurrentBounds(bbox);
      setDownloadOptions(generateDownloadOptions(bbox));
      setShowModal(true);
    }
  };

  // Update options when bounds change while modal is open
  useEffect(() => {
    if (showModal && bounds) {
      const bbox = parseBounds(bounds);
      if (bbox && currentBounds) {
        // Check if bounds have changed significantly
        const boundsChanged = Math.abs(bbox[0] - currentBounds[0]) > 0.01 ||
                             Math.abs(bbox[1] - currentBounds[1]) > 0.01 ||
                             Math.abs(bbox[2] - currentBounds[2]) > 0.01 ||
                             Math.abs(bbox[3] - currentBounds[3]) > 0.01;
        
        if (boundsChanged) {
          const timeoutId = setTimeout(() => {
            setCurrentBounds(bbox);
            setDownloadOptions(generateDownloadOptions(bbox));
          }, 1000);
          
          return () => clearTimeout(timeoutId);
        }
      }
    }
  }, [bounds, showModal, currentBounds]);

  // Check if we should show the OSM Downloads button
  const hasOSMData = searchResults.some(result => 
    result.data_source?.name?.toLowerCase().includes('openstreetmap') || 
    result.source?.toLowerCase().includes('openstreetmap') ||
    result.data_source?.name?.toLowerCase().includes('osm') ||
    result.source?.toLowerCase().includes('osm')
  );
  
  const hasOSMFilter = selectedFilters.source?.some(s => s.toLowerCase().includes('openstreetmap')) || 
                       selectedFilters.data_source?.some(s => s.toLowerCase().includes('openstreetmap')) ||
                       selectedFilters.source?.some(s => s.toLowerCase().includes('osm')) ||
                       selectedFilters.data_source?.some(s => s.toLowerCase().includes('osm'));

  // Don't show the button if no OSM data is present and no OSM filter is selected
  if (!hasOSMData && !hasOSMFilter) {
    return null;
  }

  const formatBounds = (bounds) => {
    if (!bounds || bounds.length !== 4) return '';
    const [west, south, east, north] = bounds;
    return `W: ${west.toFixed(4)}°, S: ${south.toFixed(4)}°, E: ${east.toFixed(4)}°, N: ${north.toFixed(4)}°`;
  };

  return (
    <div className="osm-downloads">
      <button 
        className={`osm-download-btn ${isMobile ? 'mobile' : ''}`}
        onClick={handleShowOptions}
        disabled={!bounds}
        title="Download OpenStreetMap data for current map area"
      >
        {isMobile && '🗺️ '}
        Download OSM Data
      </button>

      {/* Full-Screen Modal */}
      <FullScreenDownloadModal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        title="OpenStreetMap Download Options"
      >
        <OSMDownloadInterface
          downloadOptions={downloadOptions}
          currentBounds={currentBounds}
        />
      </FullScreenDownloadModal>
    </div>
  );
};

export default OSMDownloads;