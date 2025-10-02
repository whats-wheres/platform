import React from 'react';
import { useQuery } from 'react-query';
import { useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import {
  EyeIcon,
  ArrowTrendingUpIcon,
  ClockIcon
} from '@heroicons/react/24/outline';
import {
  EyeIcon as EyeIconSolid,
  FireIcon as FireIconSolid
} from '@heroicons/react/24/solid';

const MostViewedToday = ({ limit = 6, className = "" }) => {
  const navigate = useNavigate();
  
  // Fetch most viewed datasets for today
  const { data: mostViewedData, isLoading: mostViewedLoading } = useQuery(
    ['mostViewedToday', limit],
    () => apiClient.get('/datasets/datasets/popular/', {
      params: { 
        limit, 
        period: 'day', // Request today's most viewed (backend uses 'day' for today)
        include_trending: true
      }
    }).then(res => res.data),
    { 
      staleTime: 300000, // 5 minutes
      cacheTime: 600000 // 10 minutes
    }
  );

  const handleDatasetClick = (dataset) => {
    // Navigate to explore page with dataset highlighted on map
    navigate(`/explore?dataset=${dataset.id}&view=map&zoom=auto`);
  };

  const formatNumber = (num) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num?.toString() || '0';
  };

  const formatViewCount = (views) => {
    if (views === 1) return '1 view today';
    return `${formatNumber(views)} views today`;
  };

  return (
    <div className={`most-viewed-today-section ${className}`}>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center">
          <EyeIconSolid className="w-6 h-6 mr-3" style={{ color: 'var(--brand-accent-2)' }} />
          <h2 className="text-2xl font-semibold text-gray-900 dark:text-white" style={{ fontFamily: 'Raleway, sans-serif' }}>
            <span className="text-gradient-brand">Most Viewed</span> Today
          </h2>
        </div>
        <div className="flex items-center text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>
          <ClockIcon className="w-4 h-4 mr-1" />
          <span>Last 24 hours</span>
        </div>
      </div>
      
      {mostViewedLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(limit)].map((_, i) => (
            <div key={i} className="bg-white dark:bg-gray-800 rounded-lg p-6 animate-pulse border">
              <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded mb-3"></div>
              <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
              <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded w-2/3 mb-4"></div>
              <div className="flex justify-between">
                <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded w-1/3"></div>
                <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded w-1/4"></div>
              </div>
            </div>
          ))}
        </div>
      ) : mostViewedData?.popular_datasets?.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {mostViewedData.popular_datasets.slice(0, limit).map((dataset, index) => (
            <div
              key={dataset.id}
              className="rounded-lg border p-6 hover:shadow-lg transition-all cursor-pointer group hover:border-green-400"
              style={{ 
                background: 'var(--brand-bg-elevated)', 
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
              onClick={() => handleDatasetClick(dataset)}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center">
                  <span 
                    className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold mr-2" 
                    style={{ background: 'var(--brand-accent-2)', color: 'var(--brand-bg)' }}
                  >
                    {index + 1}
                  </span>
                  <span className="text-xs font-medium uppercase" style={{ color: 'var(--brand-fg-subtle)' }}>
                    {dataset.data_type}
                  </span>
                </div>
                <div className="flex items-center space-x-2">
                  {dataset.popularity_metrics?.day_views > 0 && (
                    <div className="flex items-center text-xs" style={{ color: 'var(--brand-accent-2)' }}>
                      <EyeIcon className="w-3 h-3 mr-1" />
                      {formatViewCount(dataset.popularity_metrics.day_views)}
                    </div>
                  )}
                  {dataset.popularity_metrics?.trending_score > 0 && (
                    <div className="flex items-center text-xs" style={{ color: 'var(--brand-accent-3)' }}>
                      <ArrowTrendingUpIcon className="w-3 h-3 mr-1" />
                      Hot
                    </div>
                  )}
                </div>
              </div>

              <h3 className="text-lg font-semibold mb-3 line-clamp-2 group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                {dataset.title}
              </h3>

              <p className="text-sm mb-4 line-clamp-2" style={{ color: 'var(--brand-fg-subtle)' }}>
                {dataset.description}
              </p>

              <div className="flex justify-between items-center">
                <div className="flex items-center space-x-2">
                  <span 
                    className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium" 
                    style={{ background: 'var(--brand-accent-1)', color: 'var(--brand-bg)', opacity: 0.9 }}
                  >
                    {dataset.licensing || 'Various'}
                  </span>
                </div>
                
                <div className="flex items-center space-x-2 text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                  <span>{dataset.source}</span>
                  {dataset.view_count && (
                    <>
                      <span>•</span>
                      <span>{formatNumber(dataset.view_count)} total views</span>
                    </>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-center py-8">
          <EyeIcon className="w-12 h-12 mx-auto mb-4" style={{ color: 'var(--brand-fg-subtle)' }} />
          <p style={{ color: 'var(--brand-fg-subtle)' }}>No viewing data available for today</p>
          <p className="text-sm mt-2" style={{ color: 'var(--brand-fg-subtle)' }}>Check back later as usage data is updated</p>
        </div>
      )}

      {/* View More Link */}
      {mostViewedData?.popular_datasets?.length > 0 && (
        <div className="text-center mt-8">
          <button
            onClick={() => navigate('/discover?filter=most_viewed&period=day')}
            className="font-semibold text-sm transition-colors hover:text-gradient-brand"
            style={{ 
              fontFamily: 'Open Sans, sans-serif', 
              fontWeight: '500', 
              color: 'var(--brand-accent-2)' 
            }}
          >
            View All Today's Popular Datasets →
          </button>
        </div>
      )}
    </div>
  );
};

export default MostViewedToday;