import React, { useState, useEffect, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import InteractiveMapView from '../components/InteractiveMapView';
import MobileActionBar from '../components/MobileActionBar';
import { calculateAreaKm2, formatFileSize } from '../utils/geoUtils';
import { trackAndOpenDatasetDownload } from '../utils/downloadTracking';
import {
  getLicensingDisplayName,
  getLicensingColour,
  getPricingDisplayName,
  getPricingColour,
  getAccessRequirementsDisplayName,
  getAccessRequirementsColour
} from '../utils/licensingUtils';

const DatasetDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [dataset, setDataset] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isMobile, setIsMobile] = useState(false);
  const [showAllKeywords, setShowAllKeywords] = useState(false);
  const [mapExpanded, setMapExpanded] = useState(true);
  const [activeTab, setActiveTab] = useState('overview');
  const [showOriginalLayout, setShowOriginalLayout] = useState(false);

  useEffect(() => {
    const fetchDataset = async () => {
      try {
        setLoading(true);
        const response = await apiClient.get(`/datasets/datasets/${id}/`);
        const datasetData = response.data.properties || response.data;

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
          setError('Error loading dataset. Please try again later.');
        }
      } finally {
        setLoading(false);
      }
    };

    if (id) {
      fetchDataset();
    }
  }, [id]);

  useEffect(() => {
    const checkIsMobile = () => {
      setIsMobile(window.innerWidth <= 768);
    };
    checkIsMobile();
    window.addEventListener('resize', checkIsMobile);
    return () => window.removeEventListener('resize', checkIsMobile);
  }, []);

  const formatLastUpdated = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric'
    });
  };

  const getDataTypeIcon = (dataType) => {
    const icons = {
      'vector': '🗺️',
      'raster': '🖼️',
      'point': '📍',
      'satellite': '🛰️',
      'elevation': '⛰️',
      'administrative': '🏛️',
      'transportation': '🚗',
      'demographic': '👥',
      'environmental': '🌱',
      'climate': '🌤️'
    };
    return icons[dataType?.toLowerCase()] || '📄';
  };


  const geometryToBbox = (geometry) => {
    if (!geometry) return null;
    try {
      if (geometry.type === 'Point') {
        const [lon, lat] = geometry.coordinates;
        const buffer = 0.01;
        return [lon - buffer, lat - buffer, lon + buffer, lat + buffer];
      }
      if (geometry.type === 'Polygon') {
        const coords = geometry.coordinates[0];
        const lons = coords.map(c => c[0]);
        const lats = coords.map(c => c[1]);
        return [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
      }
      return null;
    } catch (error) {
      console.warn('Error calculating bbox from geometry:', error);
      return null;
    }
  };

  const createGeoJsonFootprint = (geometry) => {
    if (!geometry) return null;
    try {
      return {
        type: 'Feature',
        properties: {},
        geometry: geometry
      };
    } catch (error) {
      console.warn('Error creating GeoJSON footprint:', error);
      return null;
    }
  };

  const getMapCenter = (geometry, bbox) => {
    if (bbox && Array.isArray(bbox) && bbox.length === 4) {
      return [
        (bbox[0] + bbox[2]) / 2,
        (bbox[1] + bbox[3]) / 2
      ];
    }
    if (geometry) {
      const calculatedBbox = geometryToBbox(geometry);
      if (calculatedBbox) {
        return [
          (calculatedBbox[0] + calculatedBbox[2]) / 2,
          (calculatedBbox[1] + calculatedBbox[3]) / 2
        ];
      }
    }
    return [-2.0, 54.5];
  };

  const handleAccessData = async () => {
    await trackAndOpenDatasetDownload(dataset.id, handleAccessDataFallback);
  };

  const handleAccessDataFallback = () => {
    if (dataset?.source_url) {
      window.open(dataset.source_url, '_blank');
      return;
    }
    if (dataset?.access_url) {
      window.open(dataset.access_url, '_blank');
      return;
    }
    if (dataset?.endpoints && dataset.endpoints.length > 0) {
      const primaryEndpoint = dataset.endpoints.find(ep => ep.is_primary);
      if (primaryEndpoint) {
        window.open(primaryEndpoint.url, '_blank');
        return;
      }
      const firstEndpoint = dataset.endpoints[0];
      window.open(firstEndpoint.url, '_blank');
      return;
    }
    const dataSourceName = dataset.data_source?.name || 'data';
    const searchQuery = encodeURIComponent(`${dataset.title} ${dataSourceName} download`);
    window.open(`https://www.google.com/search?q=${searchQuery}`, '_blank');
  };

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
          <p style={{ color: 'var(--brand-fg-muted)' }}>Loading dataset...</p>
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
      <div className="brand-surface shadow-sm border-b relative" style={{ borderColor: 'rgba(232, 232, 232, 0.1)', zIndex: 1000 }}>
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
            <div className="flex items-center space-x-3 relative" style={{ zIndex: 1001 }}>
              {/* Layout Toggle Button */}
              <button
                onClick={() => setShowOriginalLayout(!showOriginalLayout)}
                className="px-4 py-2 text-sm rounded-lg border transition-colors flex items-center relative"
                style={{
                  borderColor: 'var(--brand-border)',
                  color: 'var(--brand-fg-muted)',
                  backgroundColor: showOriginalLayout ? 'var(--brand-accent-1)' : 'transparent',
                  zIndex: 9999
                }}
                title={showOriginalLayout ? 'Switch to New Layout' : 'Switch to Original Layout'}
              >
                <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 10h16M4 14h16M4 18h16" />
                </svg>
                {showOriginalLayout ? 'New Layout' : 'Original Layout'}
              </button>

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
                <div className="flex items-center gap-2">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getPricingColour(dataset.pricing)}`}>
                    {getPricingDisplayName(dataset.pricing)}
                  </span>
                  <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getAccessRequirementsColour(dataset.access_requirements)}`}>
                    {getAccessRequirementsDisplayName(dataset.access_requirements)}
                  </span>
                </div>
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

      {/* Main Content Area */}
      <div className="w-full px-6 xl:px-12 py-6">
        {!showOriginalLayout ? (
          // NEW LAYOUT - Complete structure
          <div className="max-w-6xl mx-auto">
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
                            : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                        }`}
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={tab.icon} />
                        </svg>
                        <span>{tab.label}</span>
                      </button>
                    ))}
                  </div>
                </div>

                {/* Tab Content */}
                <div className="p-6">
                  {activeTab === 'overview' && (
                    <div className="space-y-6">
                      {/* Description */}
                      <div>
                        <h3 className="font-primary text-lg mb-4" style={{
                          color: 'var(--brand-fg)',
                          fontWeight: 'var(--font-weight-medium)'
                        }}>Description</h3>
                        <p className="font-secondary leading-relaxed" style={{
                          color: 'var(--brand-fg-muted)',
                          fontSize: 'var(--text-sm)',
                          lineHeight: 'var(--leading-relaxed)'
                        }}>
                          {dataset.description}
                        </p>
                      </div>

                      {/* Keywords */}
                      {dataset.keywords && dataset.keywords.length > 0 && (
                        <div>
                          <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>Keywords</h4>
                          <div className="flex flex-wrap gap-2">
                            {(showAllKeywords ? dataset.keywords : dataset.keywords.slice(0, 8)).map((keyword, index) => (
                              <span
                                key={index}
                                className="px-2 py-1 text-xs rounded-md"
                                style={{
                                  backgroundColor: 'rgba(59, 130, 246, 0.1)',
                                  color: 'var(--brand-accent-1)',
                                  border: '1px solid rgba(59, 130, 246, 0.2)'
                                }}
                              >
                                {keyword}
                              </span>
                            ))}
                            {dataset.keywords.length > 8 && (
                              <button
                                onClick={() => setShowAllKeywords(!showAllKeywords)}
                                className="px-2 py-1 text-xs rounded-md transition-colors"
                                style={{
                                  backgroundColor: 'var(--brand-bg-elevated)',
                                  color: 'var(--brand-fg-muted)',
                                  border: '1px solid var(--brand-border)'
                                }}
                              >
                                {showAllKeywords ? 'Show Less' : `+${dataset.keywords.length - 8} more`}
                              </button>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {activeTab === 'technical' && (
                    <div className="space-y-6">
                      {/* Technical Information */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        {/* File Information */}
                        {(dataset.formats_available?.length > 0 || dataset.total_file_size) && (
                          <div>
                            <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>File Information</h4>
                            <dl className="space-y-2 text-sm">
                              {dataset.formats_available?.length > 0 && (
                                <div className="flex justify-between">
                                  <dt style={{ color: 'var(--brand-fg-muted)' }}>Available Formats:</dt>
                                  <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                                    {dataset.formats_available.join(', ')}
                                  </dd>
                                </div>
                              )}
                              {dataset.total_file_size && (
                                <div className="flex justify-between">
                                  <dt style={{ color: 'var(--brand-fg-muted)' }}>Total Size:</dt>
                                  <dd className="font-mono font-medium" style={{ color: 'var(--brand-fg)' }}>
                                    {formatFileSize(dataset.total_file_size)}
                                  </dd>
                                </div>
                              )}
                            </dl>
                          </div>
                        )}
                      </div>

                      {/* Licensing Information */}
                      <div>
                        <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>Licensing & Access</h4>
                        <dl className="space-y-2 text-sm">
                          <div className="flex justify-between">
                            <dt style={{ color: 'var(--brand-fg-muted)' }}>Legal Licence:</dt>
                            <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                              {getLicensingDisplayName(dataset.licensing)}
                            </dd>
                          </div>
                          <div className="flex justify-between">
                            <dt style={{ color: 'var(--brand-fg-muted)' }}>Pricing:</dt>
                            <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                              {getPricingDisplayName(dataset.pricing)}
                            </dd>
                          </div>
                          <div className="flex justify-between">
                            <dt style={{ color: 'var(--brand-fg-muted)' }}>Access Requirements:</dt>
                            <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                              {getAccessRequirementsDisplayName(dataset.access_requirements)}
                            </dd>
                          </div>
                        </dl>
                      </div>

                      {/* Source Information */}
                      <div>
                        <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>Source Information</h4>
                        <dl className="space-y-2 text-sm">
                          <div className="flex justify-between">
                            <dt style={{ color: 'var(--brand-fg-muted)' }}>Data Source:</dt>
                            <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                              {dataset.source}
                            </dd>
                          </div>
                          {dataset.updated_at && (
                            <div className="flex justify-between">
                              <dt style={{ color: 'var(--brand-fg-muted)' }}>Last Updated:</dt>
                              <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>
                                {formatLastUpdated(dataset.updated_at)}
                              </dd>
                            </div>
                          )}
                        </dl>
                      </div>
                    </div>
                  )}

                  {activeTab === 'access' && (
                    <div className="space-y-6">
                      {/* Access Requirements */}
                      <div>
                        <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>Access Requirements</h4>
                        <div className="space-y-3">
                          <div className="flex items-center justify-between p-3 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                            <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Pricing:</span>
                            <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getPricingColour(dataset.pricing)}`}>
                              {getPricingDisplayName(dataset.pricing)}
                            </span>
                          </div>
                          <div className="flex items-center justify-between p-3 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                            <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Access Requirements:</span>
                            <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getAccessRequirementsColour(dataset.access_requirements)}`}>
                              {getAccessRequirementsDisplayName(dataset.access_requirements)}
                            </span>
                          </div>
                          <div className="flex items-center justify-between p-3 rounded-lg" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
                            <span className="text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Currently Available:</span>
                            <span className={`text-xs px-2 py-1 rounded`} style={{
                              backgroundColor: dataset.is_active ? 'rgba(107, 255, 37, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                              color: dataset.is_active ? 'var(--brand-accent-3)' : '#ef4444',
                              border: `1px solid ${dataset.is_active ? 'rgba(107, 255, 37, 0.2)' : 'rgba(239, 68, 68, 0.2)'}`
                            }}>
                              {dataset.is_active ? 'Yes' : 'No'}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Download Options */}
                      <div>
                        <h4 className="font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>Download Options</h4>
                        <div className="space-y-3">
                          <button
                            onClick={handleAccessData}
                            className="w-full px-6 py-3 text-white rounded-lg transition-colors flex items-center justify-center"
                            style={{ background: 'var(--gradient-primary)' }}
                            onMouseEnter={(e) => e.target.style.background = 'var(--gradient-hover)'}
                            onMouseLeave={(e) => e.target.style.background = 'var(--gradient-primary)'}
                          >
                            <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3M3 17V7a2 2 0 012-2h6l2 2h6a2 2 0 012 2v10a2 2 0 01-2-2H5a2 2 0 01-2-2z" />
                            </svg>
                            Access Dataset
                          </button>
                          {dataset.formats_available?.length > 0 && (
                            <div className="text-xs text-center" style={{ color: 'var(--brand-fg-muted)' }}>
                              Available in: {dataset.formats_available.join(', ')}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        ) : (
          // ORIGINAL LAYOUT - Complete structure
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
            <div className="lg:col-span-3 space-y-6">
              {/* Map Visualization - Enhanced and Enlarged */}
              {(dataset.geometry || dataset.bbox) && (
                <div className="brand-surface p-4">
                  <div className="flex items-center justify-between mb-3">
                    <h2 className="font-primary text-xl" style={{
                      color: 'var(--brand-fg)',
                      fontWeight: 'var(--font-weight-medium)'
                    }}>Geographic Coverage</h2>
                    <div className="flex items-center space-x-2 text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      <span>Interactive Map</span>
                    </div>
                  </div>

                  <div className="h-[400px] md:h-[600px] lg:h-[1000px] rounded-lg overflow-hidden border" style={{
                    borderColor: 'var(--brand-border)',
                    boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'
                  }}>
                    {mapProps && <InteractiveMapView {...mapProps} />}
                  </div>
                </div>
              )}

              {/* Description */}
              <div className="brand-surface p-6">
                <h3 className="font-primary text-lg mb-4" style={{
                  color: 'var(--brand-fg)',
                  fontWeight: 'var(--font-weight-medium)'
                }}>Description</h3>
                <p className="font-secondary leading-relaxed mb-3" style={{
                  color: 'var(--brand-fg-muted)',
                  fontSize: 'var(--text-sm)',
                  lineHeight: 'var(--leading-relaxed)'
                }}>
                  {dataset.description}
                </p>

                {/* Tags/Keywords */}
                {dataset.keywords && dataset.keywords.length > 0 && (
                  <div className="mt-4">
                    <h4 className="font-medium mb-2" style={{ color: 'var(--brand-fg)' }}>Keywords</h4>
                    <div className="flex flex-wrap gap-2">
                      {(showAllKeywords ? dataset.keywords : dataset.keywords.slice(0, 8)).map((keyword, index) => (
                        <span
                          key={index}
                          className="px-2 py-1 text-xs rounded-md"
                          style={{
                            backgroundColor: 'rgba(59, 130, 246, 0.1)',
                            color: 'var(--brand-accent-1)',
                            border: '1px solid rgba(59, 130, 246, 0.2)'
                          }}
                        >
                          {keyword}
                        </span>
                      ))}
                      {dataset.keywords.length > 8 && (
                        <button
                          onClick={() => setShowAllKeywords(!showAllKeywords)}
                          className="px-2 py-1 text-xs rounded-md transition-colors"
                          style={{
                            backgroundColor: 'var(--brand-bg-elevated)',
                            color: 'var(--brand-fg-muted)',
                            border: '1px solid var(--brand-border)'
                          }}
                        >
                          {showAllKeywords ? 'Show Less' : `+${dataset.keywords.length - 8} more`}
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Sidebar */}
            <div className="lg:col-span-1">
              <div className="sticky top-8 space-y-4">

                {/* Quick Actions */}
                <div className="brand-surface p-4">
                  <h3 className="font-primary text-lg mb-3" style={{
                    color: 'var(--brand-fg)',
                    fontWeight: 'var(--font-weight-medium)'
                  }}>Quick Actions</h3>
                  <div className="space-y-3">
                    <button
                      onClick={handleAccessData}
                      className="w-full px-4 py-2 text-white rounded-lg transition-colors flex items-center justify-center"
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
                      className="btn-secondary w-full flex items-center justify-center"
                    >
                      <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.367 2.684 3 3 0 00-5.367-2.684z" />
                      </svg>
                      Share Dataset
                    </button>
                  </div>
                </div>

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
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Legal Licence:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{getLicensingDisplayName(dataset.licensing)}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Pricing:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{getPricingDisplayName(dataset.pricing)}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt style={{ color: 'var(--brand-fg-muted)' }}>Access Requirements:</dt>
                          <dd className="font-medium" style={{ color: 'var(--brand-fg)' }}>{getAccessRequirementsDisplayName(dataset.access_requirements)}</dd>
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
        )}
      </div>
    </div>
  );
};

export default DatasetDetail;