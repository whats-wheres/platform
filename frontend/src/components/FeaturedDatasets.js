import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from 'react-query';
import apiClient from '../utils/api';
import { 
  StarIcon, 
  ArrowRightIcon,
  EyeIcon,
  CalendarDaysIcon,
  CheckBadgeIcon,
  SparklesIcon 
} from '@heroicons/react/24/solid';
import {
  GlobeEuropeAfricaIcon,
  MapIcon,
  ChartBarIcon,
  DocumentTextIcon,
  PhotoIcon
} from '@heroicons/react/24/outline';

const FeaturedDatasets = ({ 
  limit = 6, 
  showTitle = true, 
  className = "",
  showDescription = true,
  cardStyle = "default" // "default", "compact", "detailed"
}) => {
  // Fetch featured datasets - high-quality, well-documented datasets
  const { data: featuredData, isLoading } = useQuery(
    ['featured', limit], 
    () => apiClient.get(`/datasets/datasets/featured/?limit=${limit}`)
      .then(res => res.data),
    { 
      staleTime: 600000, // Consider stale after 10 minutes
      cacheTime: 1800000, // Keep in cache for 30 minutes
      refetchOnWindowFocus: false
    }
  );

  // Fallback to high-quality datasets if no featured endpoint
  const { data: qualityData, isLoading: qualityLoading } = useQuery(
    ['quality', limit], 
    () => apiClient.get(`/datasets/datasets/popular/?limit=${limit}&min_quality_score=0.8&period=month`)
      .then(res => res.data),
    { 
      enabled: !featuredData && !isLoading,
      staleTime: 600000 
    }
  );

  const finalLoading = isLoading || (!featuredData && qualityLoading);
  const datasets = featuredData?.featured_datasets || qualityData?.popular_datasets || [];
  const isFeatured = Boolean(featuredData?.featured_datasets);

  // Data type icons for visual consistency
  const dataTypeIcons = {
    vector: GlobeEuropeAfricaIcon,
    raster: PhotoIcon,
    timeseries: ChartBarIcon,
    tabular: DocumentTextIcon,
    elevation: MapIcon,
    default: GlobeEuropeAfricaIcon
  };

  const getFeaturedBadge = (dataset) => {
    if (!isFeatured) return null;
    
    const score = dataset.quality_score || dataset.featured_score || 0;
    if (score >= 0.9) {
      return (
        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium" style={{ background: 'var(--brand-accent-3)', color: 'var(--brand-bg)' }}>
          <CheckBadgeIcon className="w-3 h-3 mr-1" />
          Premium
        </span>
      );
    } else if (score >= 0.8) {
      return (
        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium" style={{ background: 'var(--brand-accent-1)', color: 'var(--brand-bg)' }}>
          <StarIcon className="w-3 h-3 mr-1" />
          Featured
        </span>
      );
    }
    return null;
  };

  const formatViewCount = (count) => {
    if (count >= 1000000) return `${(count / 1000000).toFixed(1)}M`;
    if (count >= 1000) return `${(count / 1000).toFixed(1)}K`;
    return count?.toString() || '0';
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'Unknown';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', { 
      year: 'numeric', 
      month: 'short', 
      day: 'numeric' 
    });
  };

  const getDataTypeIcon = (dataType) => {
    const IconComponent = dataTypeIcons[dataType?.toLowerCase()] || dataTypeIcons.default;
    return IconComponent;
  };

  if (finalLoading) {
    return (
      <div className={`${className}`}>
        {showTitle && (
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-2xl font-semibold" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
              Loading...
            </h2>
          </div>
        )}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(limit)].map((_, i) => (
            <div key={i} className="rounded-lg p-6 animate-pulse backdrop-blur-sm" style={{ background: 'rgba(255, 255, 255, 0.05)' }}>
              <div className="h-4 rounded mb-3" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
              <div className="h-3 rounded mb-2" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
              <div className="h-3 rounded w-2/3" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (!datasets || datasets.length === 0) {
    return null;
  }

  return (
    <div className={`${className}`}>
      {showTitle && (
        <div className="flex justify-between items-center mb-6">
          <div className="flex items-center space-x-3">
            <SparklesIcon className="w-6 h-6" style={{ color: 'var(--brand-accent-1)' }} />
            <h2 className="text-2xl font-semibold" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
              <span className="text-gradient-brand">Featured</span> Datasets
            </h2>
            {isFeatured && (
              <div className="flex items-center text-sm" style={{ color: 'var(--brand-accent-1)' }}>
                <CheckBadgeIcon className="w-4 h-4 mr-1" />
                Curated
              </div>
            )}
          </div>
          <Link 
            to="/explore?featured=true"
            className="font-semibold text-sm flex items-center transition-colors hover:text-gradient-brand"
            style={{ 
              fontFamily: 'Open Sans, sans-serif', 
              fontWeight: '500', 
              color: 'var(--brand-accent-2)' 
            }}
          >
            View All <ArrowRightIcon className="ml-2 h-4 w-4" />
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {datasets.map((dataset, index) => {
          const DataTypeIcon = getDataTypeIcon(dataset.data_type);
          
          return (
            <div 
              key={dataset.id} 
              className="rounded-lg border p-6 hover:shadow-lg transition-all cursor-pointer group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
              onClick={() => {
                if (dataset.source_url || dataset.access_url) {
                  window.open(dataset.source_url || dataset.access_url, '_blank');
                }
              }}
            >
              <div className="flex justify-between items-start mb-4">
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                    <DataTypeIcon className="w-5 h-5" style={{ color: 'var(--brand-accent-2)' }} />
                  </div>
                  <div className="flex items-center space-x-2">
                    <span className="text-sm font-medium" style={{ color: 'var(--brand-fg-subtle)' }}>
                      #{index + 1}
                    </span>
                    {getFeaturedBadge(dataset)}
                  </div>
                </div>
                <div className="flex items-center space-x-3 text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>
                  <div className="flex items-center">
                    <EyeIcon className="w-4 h-4 mr-1" />
                    <span>{formatViewCount(
                      dataset.featured_metrics?.total_views || 
                      dataset.popularity_metrics?.total_views || 
                      dataset.view_count || 0
                    )}</span>
                  </div>
                </div>
              </div>

              <h3 className="text-lg font-semibold mb-3 line-clamp-2 group-hover:text-gradient-brand transition-colors" 
                  style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                {dataset.title}
              </h3>

              {showDescription && (
                <p className="text-sm mb-4 line-clamp-3" style={{ color: 'var(--brand-fg-subtle)' }}>
                  {dataset.description}
                </p>
              )}

              <div className="flex justify-between items-center mb-4">
                <div className="flex items-center space-x-2">
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium" 
                        style={{ background: 'var(--brand-accent-2)', color: 'var(--brand-bg)', opacity: 0.9 }}>
                    {dataset.data_type || 'Unknown'}
                  </span>
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium" 
                        style={{ background: 'var(--brand-accent-3)', color: 'var(--brand-bg)', opacity: 0.9 }}>
                    {dataset.licensing || 'Open'}
                  </span>
                </div>
              </div>

              <div className="flex justify-between items-center text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                <div className="flex items-center">
                  <CalendarDaysIcon className="w-3 h-3 mr-1" />
                  <span>Updated {formatDate(dataset.last_updated || dataset.created_at)}</span>
                </div>
                <span className="font-medium">
                  {dataset.source}
                </span>
              </div>

              {isFeatured && dataset.featured_reason && (
                <div className="mt-4 pt-3 border-t" style={{ borderColor: 'rgba(232, 232, 232, 0.1)' }}>
                  <div className="flex items-start">
                    <StarIcon className="w-3 h-3 mt-0.5 mr-2 flex-shrink-0" style={{ color: 'var(--brand-accent-1)' }} />
                    <p className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                      {dataset.featured_reason}
                    </p>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {showDescription && (
        <div className="mt-6 text-center">
          <p className="text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>
            {isFeatured 
              ? 'These datasets are carefully selected for their quality, documentation, and community value'
              : 'High-quality datasets selected based on user ratings and data completeness'
            }
          </p>
        </div>
      )}
    </div>
  );
};

export default FeaturedDatasets;