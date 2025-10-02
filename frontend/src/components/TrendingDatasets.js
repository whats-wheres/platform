import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from 'react-query';
import apiClient from '../utils/api';
import { 
  FireIcon, 
  ArrowTrendingUpIcon,
  EyeIcon,
  ChartBarIcon 
} from '@heroicons/react/24/solid';

const TrendingDatasets = ({ 
  limit = 6, 
  showTitle = true, 
  className = "",
  period = "week",
  fallbackToPopular = true 
}) => {
  // Fetch trending datasets
  const { data: trendingData, isLoading: trendingLoading } = useQuery(
    ['trending', limit], 
    () => apiClient.get(`/datasets/datasets/trending/?limit=${limit}&min_score=0.1`)
      .then(res => res.data),
    { 
      refetchInterval: 300000, // Refresh every 5 minutes
      staleTime: 240000 // Consider stale after 4 minutes
    }
  );

  // Fallback to popular datasets if trending returns empty
  const { data: popularData, isLoading: popularLoading } = useQuery(
    ['popular', limit, period], 
    () => apiClient.get(`/datasets/datasets/popular/?limit=${limit}&period=${period}`)
      .then(res => res.data),
    { 
      enabled: fallbackToPopular && (!trendingData || trendingData.count === 0),
      staleTime: 300000 
    }
  );

  const isLoading = trendingLoading || (fallbackToPopular && popularLoading);
  const datasets = trendingData?.count > 0 
    ? trendingData.trending_datasets 
    : (popularData?.popular_datasets || []);
  const isTrending = trendingData?.count > 0;

  const getTrendingBadge = (dataset) => {
    if (!isTrending) return null;
    
    const score = dataset.trending_metrics?.trending_score || 0;
    if (score >= 0.5) {
      return (
        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-300">
          <FireIcon className="w-3 h-3 mr-1" />
          Hot
        </span>
      );
    } else if (score >= 0.2) {
      return (
        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-300">
          <ArrowTrendingUpIcon className="w-3 h-3 mr-1" />
          Rising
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

  if (isLoading) {
    return (
      <div className={`${className}`}>
        {showTitle && (
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white stealth:text-slate-200">
              Loading...
            </h2>
          </div>
        )}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="bg-gray-50 dark:bg-slate-700 stealth:bg-slate-800 rounded-lg p-6 animate-pulse">
              <div className="h-4 bg-gray-300 dark:bg-slate-600 rounded mb-3"></div>
              <div className="h-3 bg-gray-300 dark:bg-slate-600 rounded mb-2"></div>
              <div className="h-3 bg-gray-300 dark:bg-slate-600 rounded w-2/3"></div>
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
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white stealth:text-slate-200">
              {isTrending ? 'Trending This Week' : 'Popular Datasets'}
            </h2>
            {isTrending && (
              <div className="flex items-center text-sm text-orange-600 dark:text-orange-400">
                <FireIcon className="w-4 h-4 mr-1" />
                Live Trends
              </div>
            )}
          </div>
          <Link 
            to="/explore"
            className="text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 stealth:text-blue-300 stealth:hover:text-blue-200 font-semibold text-sm flex items-center"
          >
            View All <ArrowTrendingUpIcon className="ml-2 h-4 w-4" />
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {datasets.map((dataset, index) => (
          <div 
            key={dataset.id} 
            className="bg-white dark:bg-slate-800 stealth:bg-slate-900 rounded-lg p-6 shadow-sm border border-gray-200 dark:border-slate-700 stealth:border-slate-800 hover:shadow-md hover:border-blue-300 dark:hover:border-blue-600 stealth:hover:border-blue-700 transition-all duration-200 group cursor-pointer"
          >
            <div className="flex justify-between items-start mb-3">
              <div className="flex items-center space-x-2">
                <span className="text-sm font-medium text-gray-500 dark:text-slate-400">
                  #{index + 1}
                </span>
                {getTrendingBadge(dataset)}
              </div>
              <div className="flex items-center space-x-3 text-sm text-gray-500 dark:text-slate-400">
                {isTrending && dataset.trending_metrics && (
                  <div className="flex items-center">
                    <ChartBarIcon className="w-4 h-4 mr-1" />
                    <span className="font-medium">
                      {(dataset.trending_metrics.trending_score * 100).toFixed(0)}
                    </span>
                  </div>
                )}
                <div className="flex items-center">
                  <EyeIcon className="w-4 h-4 mr-1" />
                  <span>{formatViewCount(
                    dataset.trending_metrics?.total_views || 
                    dataset.popularity_metrics?.total_views || 
                    dataset.view_count || 0
                  )}</span>
                </div>
              </div>
            </div>

            <h3 className="text-lg font-semibold text-gray-900 dark:text-white stealth:text-slate-200 mb-3 line-clamp-2 group-hover:text-blue-600 dark:group-hover:text-blue-400 stealth:group-hover:text-blue-300 transition-colors">
              {dataset.title}
            </h3>

            <p className="text-gray-600 dark:text-slate-300 stealth:text-slate-400 text-sm mb-4 line-clamp-3">
              {dataset.description}
            </p>

            <div className="flex justify-between items-center">
              <div className="flex items-center space-x-2">
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-300">
                  {dataset.data_type || 'Unknown'}
                </span>
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-300">
                  {dataset.licensing || 'Open'}
                </span>
              </div>
              
              <span className="text-xs text-gray-500 dark:text-slate-400">
                {dataset.source}
              </span>
            </div>

            {isTrending && dataset.trending_metrics?.recent_activity && (
              <div className="mt-4 pt-3 border-t border-gray-200 dark:border-slate-600">
                <div className="flex items-center justify-between text-xs text-gray-500 dark:text-slate-400">
                  <span>7-day activity</span>
                  <span className="font-medium text-green-600 dark:text-green-400">
                    +{dataset.trending_metrics.recent_activity.growth_percentage || 0}%
                  </span>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {isTrending && (
        <div className="mt-6 text-center">
          <p className="text-sm text-gray-500 dark:text-slate-400">
            Trending scores update every 5 minutes based on recent view activity
          </p>
        </div>
      )}
    </div>
  );
};

export default TrendingDatasets;