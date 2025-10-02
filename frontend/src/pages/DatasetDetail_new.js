import React, { useState, useEffect, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import InteractiveMapView from '../components/InteractiveMapView';
import MobileActionBar from '../components/MobileActionBar';
import { calculateAreaKm2, formatFileSize } from '../utils/geoUtils';
import { trackAndOpenDatasetDownload } from '../utils/downloadTracking';

const DatasetDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [dataset, setDataset] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isMobile, setIsMobile] = useState(false);
  const [showAllKeywords, setShowAllKeywords] = useState(false);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [activeTab, setActiveTab] = useState('overview');

  useEffect(() => {
    const fetchDataset = async () => {
      try {
        setLoading(true);
        // Use the direct dataset endpoint for individual dataset details
        const response = await apiClient.get(
          `/datasets/datasets/${id}/`
        );

        // Handle both GeoJSON format (with properties) and direct object format
        const datasetData = response.data.properties || response.data;

        // Map the data structure to match frontend expectations
        const mappedDataset = {
          ...datasetData,
          source: datasetData.data_source?.name || datasetData.source,
          source_description: datasetData.data_source?.description || '',
          source_url: datasetData.source_url || '',
          access_methods: datasetData.access_methods || [],
          formats_available: datasetData.formats_available || [],
          description: datasetData.description || '',
          bbox: datasetData.bbox || geometryToBbox(datasetData.geometry),
          geojson_footprint: createGeoJsonFootprint(datasetData.geometry)
        };

        setDataset(mappedDataset);
      } catch (err) {
        console.error('Error fetching dataset:', err);
        if (err.response?.status === 404) {
          setError('Dataset not found.');
        } else {
          setError('Failed to load dataset details. Please try again.');
        }
      } finally {
        setLoading(false);
      }
    };

    if (id) {
      fetchDataset();
    }
  }, [id]);

  // Mobile detection
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
    };

    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  const formatLastUpdated = (dateString) => {
    if (!dateString) return 'Unknown';
    try {
      return new Date(dateString).toLocaleDateString('en-GB', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      });
    } catch {
      return 'Unknown';
    }
  };

  const getDataTypeIcon = (dataType) => {
    switch (dataType) {
      case 'vector':
        return '📍';
      case 'raster':
        return '🗺️';
      case '3d':
        return '🏢';
      case 'timeseries':
        return '📊';
      case 'tabular':
        return '📋';
      default:
        return '📄';
    }
  };

  const getLicenseColor = (licensing) => {
    switch (licensing) {
      case 'open':
        return 'bg-green-100 text-green-800 border-green-200';
      case 'commercial':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'restricted':
        return 'bg-red-100 text-red-800 border-red-200';
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200';
    }
  };

  const geometryToBbox = (geometry) => {
    if (!geometry || !geometry.coordinates) return null;

    try {
      const coords = geometry.coordinates[0]; // Get the outer ring for polygons
      const lngs = coords.map(coord => coord[0]);
      const lats = coords.map(coord => coord[1]);

      return [
        Math.min(...lngs), // west
        Math.min(...lats), // south
        Math.max(...lngs), // east
        Math.max(...lats)  // north
      ];
    } catch (error) {
      console.warn('Error converting geometry to bbox:', error);
      return null;
    }
  };

  const createGeoJsonFootprint = (geometry) => {
    if (!geometry) return null;

    try {
      return {
        type: 'FeatureCollection',
        features: [{
          type: 'Feature',
          geometry: geometry,
          properties: {}
        }]
      };
    } catch (error) {
      console.warn('Error creating GeoJSON footprint:', error);
      return null;
    }
  };

  const getMapCenter = (geometry, bbox) => {
    if (bbox && Array.isArray(bbox) && bbox.length === 4) {
      return [
        (bbox[0] + bbox[2]) / 2, // lon center (MapLibre expects [lon, lat])
        (bbox[1] + bbox[3]) / 2  // lat center
      ];
    }

    if (geometry) {
      const calculatedBbox = geometryToBbox(geometry);
      if (calculatedBbox) {
        return [
          (calculatedBbox[0] + calculatedBbox[2]) / 2, // lon center (MapLibre expects [lon, lat])
          (calculatedBbox[1] + calculatedBbox[3]) / 2  // lat center
        ];
      }
    }

    // Default to UK centre (MapLibre expects [lon, lat])
    return [-2.0, 54.5];
  };

  const handleAccessData = async () => {
    // Use the shared utility to track and open download
    await trackAndOpenDatasetDownload(dataset.id, handleAccessDataFallback);
  };

  const handleAccessDataFallback = () => {
    // Original logic as fallback
    // Check for legacy URL fields first (backwards compatibility)
    if (dataset?.source_url) {
      window.open(dataset.source_url, '_blank');
      return;
    }
    if (dataset?.access_url) {
      window.open(dataset.access_url, '_blank');
      return;
    }

    // Use dataset endpoints - prefer primary endpoint
    if (dataset?.endpoints && dataset.endpoints.length > 0) {
      // Find primary endpoint first
      const primaryEndpoint = dataset.endpoints.find(ep => ep.is_primary);
      if (primaryEndpoint) {
        window.open(primaryEndpoint.url, '_blank');
        return;
      }

      // Fall back to first available endpoint
      const firstEndpoint = dataset.endpoints[0];
      window.open(firstEndpoint.url, '_blank');
      return;
    }

    // Last resort: search for the dataset online
    const dataSourceName = dataset.data_source?.name || 'data';
    const searchQuery = encodeURIComponent(`${dataset.title} ${dataSourceName} download`);
    window.open(`https://www.google.com/search?q=${searchQuery}`, '_blank');
  };

  // Memoize map props to prevent unnecessary re-renders when showAllKeywords changes
  const mapProps = useMemo(() => {
    if (!dataset) return null;

    return {
      height: "100%",
      center: getMapCenter(dataset.geometry, dataset.bbox),
      zoom: 6,
      datasets: [{
        id: dataset.id,
        title: dataset.title,
        bbox: dataset.bbox,
        geojson_footprint: dataset.geojson_footprint,
        data_type: dataset.data_type,
        licensing: dataset.licensing,
        data_source: dataset.data_source
      }],
      selectedFilters: {
        source: dataset.data_source?.name ? [dataset.data_source.name] : []
      },
      showBoundingBoxes: true,
      showDatasetPoints: true,
      className: "w-full"
    };
  }, [dataset]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--brand-bg)' }}>
        <div className="text-center">
          <div className="w-12 h-12 border-2 rounded-full animate-spin mx-auto mb-4" style={{
            borderColor: 'var(--brand-accent-1)',
            borderTopColor: 'transparent'
          }}></div>
          <p style={{ color: 'var(--brand-fg-muted)' }}>Loading dataset details...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--brand-bg)' }}>
        <div className="text-center max-w-md mx-auto p-6">
          <div className="text-6xl mb-4">⚠️</div>
          <h2 className="font-primary text-2xl font-bold mb-4" style={{
            color: 'var(--brand-fg)',
            fontWeight: 'var(--font-weight-medium)'
          }}>Error Loading Dataset</h2>
          <p className="mb-6" style={{ color: 'var(--brand-fg-muted)' }}>{error}</p>
          <button
            onClick={() => navigate(-1)}
            className="btn-primary"
          >
            Go Back
          </button>
        </div>
      </div>
    );
  }

  if (!dataset) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--brand-bg)' }}>
        <div className="text-center max-w-md mx-auto p-6">
          <div className="text-6xl mb-4">📄</div>
          <h2 className="font-primary text-2xl font-bold mb-4" style={{
            color: 'var(--brand-fg)',
            fontWeight: 'var(--font-weight-medium)'
          }}>Dataset Not Found</h2>
          <p className="mb-6" style={{ color: 'var(--brand-fg-muted)' }}>The requested dataset could not be found.</p>
          <button
            onClick={() => navigate('/explore')}
            className="btn-primary"
          >
            Browse Datasets
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--brand-bg)' }}>
      {/* Header */}
      <div className="brand-surface shadow-sm border-b" style={{ borderColor: 'rgba(232, 232, 232, 0.1)' }}>
        <div className="w-full px-6 xl:px-12 py-6">
          <div className="flex items-center justify-between mb-4">
            <button
              onClick={() => navigate(-1)}
              className="flex items-center transition-colors"
              style={{ color: 'var(--brand-fg-subtle)' }}
              onMouseEnter={(e) => e.target.style.color = 'var(--brand-fg)'}
              onMouseLeave={(e) => e.target.style.color = 'var(--brand-fg-subtle)'}
            >
              <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
              </svg>
              Back to Results
            </button>

            {/* Primary Actions - Moved to Header */}
            <div className="flex items-center space-x-3">
              <button
                onClick={handleAccessData}
                className="px-6 py-2 text-white rounded-lg transition-colors flex items-center"
                style={{ background: 'var(--gradient-primary)' }}
                onMouseEnter={(e) => e.target.style.background = 'var(--gradient-hover)'}
                onMouseLeave={(e) => e.target.style.background = 'var(--gradient-primary)'}
              >
                <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3M3 17V7a2 2 0 012-2h6l2 2h6a2 2 0 012 2v10a2 2 0 01-2-2H5a2 2 0 01-2-2z" />
                </svg>
                Access Data
              </button>
              <button
                onClick={() => {
                  const shareUrl = window.location.href;
                  navigator.clipboard.writeText(shareUrl);
                  alert('Dataset link copied to clipboard!');
                }}
                className="p-2 rounded-lg border transition-colors"
                style={{
                  borderColor: 'var(--brand-border)',
                  color: 'var(--brand-fg-muted)'
                }}
                title="Share Dataset"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.367 2.684 3 3 0 00-5.367-2.684z" />
                </svg>
              </button>
            </div>
          </div>

          {/* Title and Basic Info */}
          <div className="flex items-start space-x-4">
            <div className="text-4xl">{getDataTypeIcon(dataset.data_type)}</div>
            <div className="flex-1">
              <h1 className="font-primary" style={{
                fontSize: 'var(--text-3xl)',
                fontWeight: 'var(--font-weight-medium)',
                color: 'var(--brand-fg)',
                marginBottom: 'var(--space-sm)'
              }}>{dataset.title}</h1>
              <div className="flex flex-wrap items-center gap-4 text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                <span className="flex items-center">
                  <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                  </svg>
                  {dataset.source}
                </span>
                <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getLicenseColor(dataset.licensing)}`}>
                  {dataset.licensing ? dataset.licensing.charAt(0).toUpperCase() + dataset.licensing.slice(1) : 'Unknown'} License
                </span>
                <span className="flex items-center">
                  <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.99 1.99 0 013 12V7a4 4 0 014-4z" />
                  </svg>
                  {dataset.data_type ? dataset.data_type.charAt(0).toUpperCase() + dataset.data_type.slice(1) : 'Unknown'} Data
                </span>
              </div>
            </div>
          </div>

          {/* Hero Metrics Bar */}
          <div className="mt-6 p-4 rounded-lg" style={{ backgroundColor: 'rgba(59, 130, 246, 0.05)', border: '1px solid rgba(59, 130, 246, 0.1)' }}>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center space-x-6">
                {dataset.quality_score && (
                  <div className="flex items-center space-x-2">
                    <span className="text-sm font-medium" style={{ color: 'var(--brand-fg-muted)' }}>Quality:</span>
                    <span className="text-lg font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                      {dataset.quality_score}/100
                    </span>
                  </div>
                )}
                {(dataset.view_count !== undefined || dataset.download_count !== undefined) && (
                  <div className="flex items-center space-x-4">
                    {dataset.view_count !== undefined && (
                      <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                        <span className="font-semibold" style={{ color: 'var(--brand-accent-1)' }}>{dataset.view_count}</span> views
                      </span>
                    )}
                    {dataset.download_count !== undefined && (
                      <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                        <span className="font-semibold" style={{ color: 'var(--brand-accent-2)' }}>{dataset.download_count}</span> downloads
                      </span>
                    )}
                  </div>
                )}
              </div>
              <div className="flex items-center space-x-4">
                <div className="flex items-center space-x-2">
                  <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Available:</span>
                  <span className={`text-xs px-2 py-1 rounded`} style={{
                    backgroundColor: dataset.is_active ? 'rgba(107, 255, 37, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                    color: dataset.is_active ? 'var(--brand-accent-3)' : '#ef4444',
                    border: `1px solid ${dataset.is_active ? 'rgba(107, 255, 37, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`
                  }}>
                    {dataset.is_active ? '✅ Yes' : '❌ No'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="w-full px-6 xl:px-12 py-6">
        <div className="max-w-6xl mx-auto">

          {/* Main Content - Full Width */}
          <div className="space-y-6">

            {/* Map Visualization - Collapsible */}
            {(dataset.geometry || dataset.bbox) && (
              <div className="brand-surface p-4">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-primary text-xl" style={{
                    color: 'var(--brand-fg)',
                    fontWeight: 'var(--font-weight-medium)'
                  }}>Geographic Coverage</h2>
                  <button
                    onClick={() => setMapExpanded(!mapExpanded)}
                    className="flex items-center space-x-2 text-sm px-3 py-1 rounded-lg border transition-colors"
                    style={{
                      color: 'var(--brand-fg-muted)',
                      borderColor: 'var(--brand-border)'
                    }}
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    <span>{mapExpanded ? 'Hide Map' : 'Show Interactive Map'}</span>
                    <svg className={`w-4 h-4 transition-transform ${mapExpanded ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                    </svg>
                  </button>
                </div>

                {mapExpanded && (
                  <div className="h-[400px] md:h-[600px] lg:h-[800px] rounded-lg overflow-hidden border" style={{
                    borderColor: 'var(--brand-border)',
                    boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'
                  }}>
                    {mapProps && <InteractiveMapView {...mapProps} />}
                  </div>
                )}

                {!mapExpanded && (
                  <div className="p-6 text-center border rounded-lg" style={{
                    borderColor: 'var(--brand-border)',
                    backgroundColor: 'var(--brand-bg-elevated)'
                  }}>
                    <svg className="w-12 h-12 mx-auto mb-3" style={{ color: 'var(--brand-fg-muted)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-1.447-.894L15 4m0 13V4m-6 3l6-3" />
                    </svg>
                    <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                      Click "Show Interactive Map" to view geographic coverage
                    </p>
                  </div>
                )}

                {/* Mobile Action Bar - Mobile only */}
                {isMobile && (
                  <MobileActionBar
                    bounds={dataset.bbox}
                    searchResults={[{
                      id: dataset.id,
                      title: dataset.title,
                      data_source: dataset.data_source,
                      source: dataset.source
                    }]}
                    selectedFilters={{
                      source: dataset.data_source?.name ? [dataset.data_source.name] : []
                    }}
                    focusDataset={{
                      id: dataset.id,
                      title: dataset.title
                    }}
                    className="mt-4"
                  />
                )}

                {/* Enhanced Coverage Information */}
                <div className="mt-6 space-y-4">
                </div>
              </div>
            )}

            {/* Tabbed Content Interface */}
            <div className="brand-surface">
              {/* Tab Navigation */}
              <div className="border-b" style={{ borderColor: 'var(--brand-border)' }}>
                <div className="flex space-x-0">
                  {[
                    { id: 'overview', label: 'Overview', icon: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
                    { id: 'technical', label: 'Technical Details', icon: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z' },
                    { id: 'access', label: 'Access & Download', icon: 'M12 10v6m0 0l-3-3m3 3l3-3M3 17V7a2 2 0 012-2h6l2 2h6a2 2 0 012 2v10a2 2 0 01-2-2H5a2 2 0 01-2-2z' }
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`flex items-center space-x-2 px-6 py-4 border-b-2 transition-colors ${
                        activeTab === tab.id
                          ? 'border-blue-500 text-blue-600'
                          : 'border-transparent hover:border-gray-300'
                      }`}
                      style={{
                        color: activeTab === tab.id ? 'var(--color-primary)' : 'var(--brand-fg-muted)'
                      }}
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={tab.icon} />
                      </svg>
                      <span className="font-medium">{tab.label}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Tab Content */}
              <div className="p-6">
                {activeTab === 'overview' && (
                  <div className="space-y-6">
                    {/* Description Section */}
                    <div>
                      <h3 className="font-primary text-lg mb-4" style={{
                        color: 'var(--brand-fg)',
                        fontWeight: 'var(--font-weight-medium)'
                      }}>Description</h3>
                      <p className="font-secondary leading-relaxed mb-3" style={{
                        color: 'var(--brand-fg-muted)',
                        lineHeight: '1.6'
                      }}>
                        {dataset.description || 'No description available for this dataset.'}
                      </p>

                      {/* Keywords/Tags */}
                      {dataset.keywords && dataset.keywords.length > 0 && (
                        <div className="mt-4">
                          <p className="text-sm mb-2" style={{ color: 'var(--brand-fg)' }}>Keywords:</p>
                          <div className="flex flex-wrap gap-1">
                            {(showAllKeywords ? dataset.keywords : dataset.keywords.slice(0, 6)).map((keyword, index) => (
                              <span
                                key={index}
                                className="px-2 py-1 text-xs rounded-full"
                                style={{
                                  backgroundColor: 'var(--brand-bg-elevated)',
                                  color: 'var(--brand-fg-muted)',
                                  border: '1px solid var(--brand-border)'
                                }}
                              >
                                {keyword}
                              </span>
                            ))}
                          </div>
                          {dataset.keywords.length > 6 && (
                            <button
                              onClick={() => setShowAllKeywords(!showAllKeywords)}
                              className="text-xs mt-2 text-blue-600 hover:text-blue-800"
                            >
                              {showAllKeywords ? 'Show Less' : `Show ${dataset.keywords.length - 6} More`}
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Key Information Grid */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                        <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Data Source</h4>
                        <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                          {dataset.data_source?.name || 'Not specified'}
                        </p>
                      </div>
                      <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                        <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Category</h4>
                        <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                          {dataset.category || 'Uncategorised'}
                        </p>
                      </div>
                    </div>
                  </div>
                )}

                {activeTab === 'technical' && (
                  <div className="space-y-6">
                    {/* Technical specifications content will go here */}
                    <div>
                      <h3 className="font-primary text-lg mb-4" style={{
                        color: 'var(--brand-fg)',
                        fontWeight: 'var(--font-weight-medium)'
                      }}>Technical Specifications</h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Format</h4>
                          <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                            {dataset.format || 'Not specified'}
                          </p>
                        </div>
                        <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>File Size</h4>
                          <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                            {dataset.file_size ? formatFileSize(dataset.file_size) : 'Not specified'}
                          </p>
                        </div>
                        <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>License</h4>
                          <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                            {dataset.license || 'Not specified'}
                          </p>
                        </div>
                        <div className="p-4 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Coverage Area</h4>
                          <p className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                            {dataset.bbox ? calculateAreaKm2(dataset.bbox) : 'Not specified'}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {activeTab === 'access' && (
                  <div className="space-y-6">
                    <div>
                      <h3 className="font-primary text-lg mb-4" style={{
                        color: 'var(--brand-fg)',
                        fontWeight: 'var(--font-weight-medium)'
                      }}>Access & Download Options</h3>

                      <div className="space-y-4">
                        <div className="p-4 rounded-lg border" style={{
                          backgroundColor: 'var(--brand-bg-elevated)',
                          borderColor: 'var(--brand-border)'
                        }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Direct Download</h4>
                          <p className="text-sm mb-3" style={{ color: 'var(--brand-fg-muted)' }}>
                            Download the complete dataset directly to your device.
                          </p>
                          <button
                            onClick={handleAccessData}
                            className="px-4 py-2 text-white rounded-lg transition-colors flex items-center"
                            style={{ background: 'var(--gradient-primary)' }}
                          >
                            <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3" />
                            </svg>
                            Access Data
                          </button>
                        </div>

                        <div className="p-4 rounded-lg border" style={{
                          backgroundColor: 'var(--brand-bg-elevated)',
                          borderColor: 'var(--brand-border)'
                        }}>
                          <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Share Dataset</h4>
                          <p className="text-sm mb-3" style={{ color: 'var(--brand-fg-muted)' }}>
                            Share this dataset with colleagues or bookmark for later.
                          </p>
                          <button
                            onClick={() => {
                              const shareUrl = window.location.href;
                              navigator.clipboard.writeText(shareUrl);
                              alert('Dataset link copied to clipboard!');
                            }}
                            className="btn-secondary flex items-center"
                          >
                            <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.367 2.684 3 3 0 00-5.367-2.684z" />
                            </svg>
                            Copy Link
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>

          </div>

          {/* Sidebar */}
          <div className="lg:col-span-1">
            <div className="sticky top-8 space-y-4">


              {/* Description */}
              <div className="brand-surface p-6">
                <h3 className="font-primary text-lg mb-4" style={{
                  color: 'var(--brand-fg)',
                  fontWeight: 'var(--font-weight-medium)'
                }}>Description</h3>
                <p className="font-secondary leading-relaxed mb-3" style={{
                  color: 'var(--brand-fg-muted)',
                  lineHeight: '1.6'
                }}>
                  {dataset.description || 'No description available for this dataset.'}
                </p>
                {/* Keywords/Tags */}
                {dataset.keywords && dataset.keywords.length > 0 && (
                  <div className="mt-4">
                    <p className="text-sm mb-2" style={{ color: 'var(--brand-fg)' }}>Keywords:</p>
                    <div className="flex flex-wrap gap-1">
                      {(showAllKeywords ? dataset.keywords : dataset.keywords.slice(0, 6)).map((keyword, index) => (
                        <span
                          key={index}
                          className="px-2 py-1 text-xs rounded-full"
                          style={{
                            backgroundColor: 'rgba(184, 138, 244, 0.1)',
                            color: 'var(--brand-accent-1)',
                            border: '1px solid rgba(184, 138, 244, 0.2)'
                          }}
                        >
                          {keyword}
                        </span>
                      ))}
                      {dataset.keywords.length > 6 && (
                        <button
                          type="button"
                          className="text-xs cursor-pointer hover:underline transition-colors"
                          onClick={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            setShowAllKeywords(!showAllKeywords);
                          }}
                          style={{ color: 'var(--brand-fg-subtle)' }}
                          onMouseEnter={(e) => e.target.style.color = 'var(--brand-accent-1)'}
                          onMouseLeave={(e) => e.target.style.color = 'var(--brand-fg-subtle)'}
                        >
                          {showAllKeywords
                            ? 'Show less'
                            : `+${dataset.keywords.length - 6} more`
                          }
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Technical Details */}
              <div className="brand-surface p-4">
                <h3 className="font-primary text-lg mb-3" style={{
                  color: 'var(--brand-fg)',
                  fontWeight: 'var(--font-weight-medium)'
                }}>Technical Details</h3>
                <div className="space-y-3">
                  <div>
                    <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Dataset Information</h4>
                    <dl className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <dt style={{ color: 'var(--brand-fg-muted)' }}>Data Type:</dt>
                        <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{dataset.data_type ? dataset.data_type.charAt(0).toUpperCase() + dataset.data_type.slice(1) : 'Unknown'}</dd>
                      </div>
                      <div className="flex justify-between">
                        <dt style={{ color: 'var(--brand-fg-muted)' }}>License:</dt>
                        <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{dataset.licensing ? dataset.licensing.charAt(0).toUpperCase() + dataset.licensing.slice(1) : 'Unknown'}</dd>
                      </div>
                      {dataset.coordinate_system && (
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Coordinate System:</dt>
                          <dd className="font-medium font-mono" style={{ color: 'var(--brand-fg)' }}>{dataset.coordinate_system}</dd>
                        </div>
                      )}
                      {dataset.resolution && (
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Resolution:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{dataset.resolution}m</dd>
                        </div>
                      )}
                      {(dataset.temporal_start || dataset.temporal_end) && (
                        <div>
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Temporal Coverage:</dt>
                          <dd className="font-medium text-xs mt-1" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.temporal_start && new Date(dataset.temporal_start).toLocaleDateString('en-GB')}
                            {dataset.temporal_start && dataset.temporal_end && ' - '}
                            {dataset.temporal_end && new Date(dataset.temporal_end).toLocaleDateString('en-GB')}
                          </dd>
                        </div>
                      )}
                    </dl>
                  </div>
                  <div>
                    <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Source Information</h4>
                    <dl className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <dt style={{ color: 'var(--brand-fg-muted)' }}>Provider:</dt>
                        <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{dataset.source || 'Unknown'}</dd>
                      </div>
                      {dataset.primary_access_method && (
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Access Method:</dt>
                          <dd className="font-medium capitalize" style={{ color: 'var(--brand-fg)' }}>{dataset.primary_access_method}</dd>
                        </div>
                      )}
                    </dl>
                  </div>

                  {/* Available Formats */}
                  {dataset.formats_available && dataset.formats_available.length > 0 && (
                    <div>
                      <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Available Formats</h4>
                      <dl className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Formats:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.formats_available.join(', ')}
                          </dd>
                        </div>
                      </dl>
                    </div>
                  )}
                </div>
              </div>

              {/* Dataset Stats */}
              <div className="brand-surface p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-primary text-lg" style={{
                    color: 'var(--brand-fg)',
                    fontWeight: 'var(--font-weight-medium)'
                  }}>Dataset Stats</h3>
                  {(dataset.view_count !== undefined || dataset.download_count !== undefined) && (
                    <div className="text-xs" style={{ color: 'var(--brand-fg-muted)' }}>
                      {dataset.view_count !== undefined && `${dataset.view_count} views`}
                      {dataset.view_count !== undefined && dataset.download_count !== undefined && ' • '}
                      {dataset.download_count !== undefined && `${dataset.download_count} downloads`}
                    </div>
                  )}
                </div>
                <div className="space-y-4">

                  {/* Quality Score */}
                  {dataset.quality_score && (
                    <div>
                      <div className="flex justify-between items-center mb-2">
                        <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Quality Score:</span>
                        <span className="font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                          {Math.round(dataset.quality_score)}/100
                        </span>
                      </div>
                      {(dataset.quality_completeness || dataset.quality_accuracy || dataset.quality_currentness) && (
                        <div className="text-xs space-y-1" style={{ color: 'var(--brand-fg-subtle)' }}>
                          {dataset.quality_completeness && (
                            <div>Completeness: {Math.round(dataset.quality_completeness * 100)}%</div>
                          )}
                          {dataset.quality_accuracy && (
                            <div>Accuracy: {Math.round(dataset.quality_accuracy * 100)}%</div>
                          )}
                          {dataset.quality_currentness && (
                            <div>Currency: {Math.round(dataset.quality_currentness * 100)}%</div>
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Access Status */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Public Access:</span>
                      <span className={`text-xs px-2 py-1 rounded`} style={{
                        backgroundColor: dataset.is_public ? 'rgba(107, 255, 37, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                        color: dataset.is_public ? 'var(--brand-accent-3)' : '#ef4444',
                        border: `1px solid ${dataset.is_public ? 'rgba(107, 255, 37, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`
                      }}>
                        {dataset.is_public ? 'Yes' : 'No'}
                      </span>
                    </div>
                    <div className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                      Whether dataset is openly accessible without authentication
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Available:</span>
                      <span className={`text-xs px-2 py-1 rounded`} style={{
                        backgroundColor: dataset.is_active ? 'rgba(107, 255, 37, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                        color: dataset.is_active ? 'var(--brand-accent-3)' : '#ef4444',
                        border: `1px solid ${dataset.is_active ? 'rgba(107, 255, 37, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`
                      }}>
                        {dataset.is_active ? 'Yes' : 'No'}
                      </span>
                    </div>
                    <div className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                      Whether dataset is currently online and downloadable
                    </div>
                  </div>

                  {/* Last Updated */}
                  {dataset.updated_at && (
                    <div className="pt-2 border-t" style={{ borderColor: 'rgba(232, 232, 232, 0.1)' }}>
                      <div className="flex justify-between">
                        <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Last Updated by What's Where:</span>
                        <span className="text-sm font-medium" style={{ color: 'var(--brand-fg)' }}>
                          {formatLastUpdated(dataset.updated_at)}
                        </span>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Geographic Coverage */}
              {dataset.bbox && (
                <div className="brand-surface p-4">
                  <h3 className="font-primary text-lg mb-3" style={{
                    color: 'var(--brand-fg)',
                    fontWeight: 'var(--font-weight-medium)'
                  }}>Geographic Coverage</h3>
                  <div className="space-y-3">
                    <div>
                      <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Coordinate Boundaries</h4>
                      <dl className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>West:</dt>
                          <dd className="font-mono font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.bbox[0]?.toFixed(4)}°
                          </dd>
                        </div>
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>East:</dt>
                          <dd className="font-mono font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.bbox[2]?.toFixed(4)}°
                          </dd>
                        </div>
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>North:</dt>
                          <dd className="font-mono font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.bbox[3]?.toFixed(4)}°
                          </dd>
                        </div>
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>South:</dt>
                          <dd className="font-mono font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {dataset.bbox[1]?.toFixed(4)}°
                          </dd>
                        </div>
                      </dl>
                    </div>
                    <div>
                      <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Coverage Information</h4>
                      <dl className="space-y-2 text-sm">
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Coverage Area:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                            {calculateAreaKm2(dataset.bbox) || 'Unknown'}
                          </dd>
                        </div>
                      </dl>
                    </div>
                  </div>
                </div>
              )}

            </div>
          </div>

        </div>
      </div>
    </div>
  );
};

export default DatasetDetail;