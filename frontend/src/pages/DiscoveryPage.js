import React, { useState } from 'react';
import { useQuery } from 'react-query';
import { useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import { 
  FireIcon, 
  ArrowTrendingUpIcon,
  UserGroupIcon,
  SparklesIcon,
  MagnifyingGlassIcon,
  ArrowPathIcon,
  EyeIcon,
  StarIcon
} from '@heroicons/react/24/solid';
import {
  Squares2X2Icon,
  ListBulletIcon
} from '@heroicons/react/24/outline';
import SkipNavigation from '../components/SkipNavigation';
import TrendingDatasets from '../components/TrendingDatasets';

const DiscoveryPage = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('trending');
  const [viewMode, setViewMode] = useState('grid');
  const [selectedPeriod, setSelectedPeriod] = useState('week');
  const [selectedCategory, setSelectedCategory] = useState('all');

  // Fetch dataset count for browse button
  const { data: datasetCount } = useQuery(
    'dataset-count',
    async () => {
      const response = await apiClient.get('/datasets/datasets/?page_size=1');
      return response.data.count || 0;
    },
    {
      staleTime: 5 * 60 * 1000, // 5 minutes
      cacheTime: 10 * 60 * 1000 // 10 minutes
    }
  );

  const tabs = [
    { 
      id: 'trending', 
      label: 'Trending Now', 
      icon: FireIcon, 
      description: 'Real-time trending datasets based on recent activity' 
    },
    { 
      id: 'popular', 
      label: 'Most Popular', 
      icon: ArrowTrendingUpIcon, 
      description: 'All-time and period-based most viewed datasets' 
    },
    { 
      id: 'recommended', 
      label: 'Recommended', 
      icon: SparklesIcon, 
      description: 'Personalized recommendations based on your interests' 
    },
    { 
      id: 'categories', 
      label: 'By Category', 
      icon: Squares2X2Icon, 
      description: 'Explore popular datasets grouped by data type and theme' 
    }
  ];

  const periods = [
    { id: 'day', label: 'Today' },
    { id: 'week', label: 'This Week' },
    { id: 'month', label: 'This Month' },
    { id: 'all', label: 'All Time' }
  ];

  const categories = [
    { id: 'all', label: 'All Categories' },
    { id: 'vector', label: 'Vector Data' },
    { id: 'raster', label: 'Raster Data' },
    { id: 'timeseries', label: 'Time Series' },
    { id: 'elevation', label: 'Elevation & Terrain' },
    { id: 'satellite', label: 'Satellite Imagery' },
    { id: 'boundaries', label: 'Administrative Boundaries' },
    { id: 'transport', label: 'Transportation' }
  ];

  // Fetch popular datasets
  const { data: popularData, isLoading: popularLoading, refetch: refetchPopular } = useQuery(
    ['popular', selectedPeriod, selectedCategory], 
    () => {
      const params = {
        limit: 12,
        period: selectedPeriod,
        include_trending: true
      };
      if (selectedCategory !== 'all') {
        params.data_type = selectedCategory;
      }
      return apiClient.get('/datasets/datasets/popular/', { params })
        .then(res => res.data);
    },
    { 
      enabled: activeTab === 'popular',
      staleTime: 300000 
    }
  );

  // Fetch recommendations
  const { data: recommendedData, isLoading: recommendedLoading, refetch: refetchRecommended } = useQuery(
    ['recommendations', selectedCategory], 
    () => {
      const params = { limit: 12 };
      if (selectedCategory !== 'all') {
        params.data_type = selectedCategory;
      }
      return apiClient.get('/datasets/datasets/recommendations/', { params })
        .then(res => res.data);
    },
    { 
      enabled: activeTab === 'recommended',
      staleTime: 600000 
    }
  );

  // Fetch category breakdown
  const { data: categoryData, isLoading: categoryLoading } = useQuery(
    'categoryStats', 
    () => apiClient.get('/datasets/datasets/statistics/')
      .then(res => res.data),
    { 
      enabled: activeTab === 'categories',
      staleTime: 300000 
    }
  );

  const formatNumber = (num) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num?.toString() || '0';
  };

  const refreshData = () => {
    if (activeTab === 'popular') refetchPopular();
    if (activeTab === 'recommended') refetchRecommended();
  };

  const renderTabContent = () => {
    switch (activeTab) {
      case 'trending':
        return (
          <div>
            <TrendingDatasets 
              limit={12} 
              showTitle={false} 
              fallbackToPopular={false}
              className="animate-fadeIn"
            />
          </div>
        );

      case 'popular':
        return (
          <div className="animate-fadeIn">
            <div className="flex flex-wrap items-center justify-between mb-6 gap-4">
              <div className="flex items-center space-x-4">
                <label className="flex items-center space-x-2">
                  <span className="text-sm font-medium text-gray-700 dark:text-gray-300">Period:</span>
                  <select
                    value={selectedPeriod}
                    onChange={(e) => setSelectedPeriod(e.target.value)}
                    className="px-3 py-1 border border-gray-300 dark:border-gray-600 rounded-md text-sm bg-white dark:bg-gray-800 dark:text-white"
                  >
                    {periods.map(period => (
                      <option key={period.id} value={period.id}>{period.label}</option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={refreshData}
                  className="p-2 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 transition-colors"
                  title="Refresh data"
                >
                  <ArrowPathIcon className="w-4 h-4" />
                </button>
              </div>
            </div>

            {popularLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                {[...Array(8)].map((_, i) => (
                  <div key={i} className="bg-white dark:bg-gray-800 rounded-lg p-6 animate-pulse border">
                    <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded mb-3"></div>
                    <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
                    <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded w-2/3"></div>
                  </div>
                ))}
              </div>
            ) : popularData?.popular_datasets?.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                {popularData.popular_datasets.map((dataset, index) => (
                  <div key={dataset.id} className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-6 hover:shadow-lg hover:border-blue-300 dark:hover:border-blue-600 transition-all group cursor-pointer" onClick={() => navigate(`/dataset/${dataset.id}`)}>
                    <div className="flex items-center justify-between mb-3">
                      <span className="text-sm font-medium text-gray-500 dark:text-gray-400">
                        #{index + 1}
                      </span>
                      <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400">
                        <EyeIcon className="w-4 h-4" />
                        <span>{formatNumber(dataset.popularity_metrics?.total_views || 0)}</span>
                      </div>
                    </div>

                    <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-3 line-clamp-2 group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors">
                      {dataset.title}
                    </h3>

                    <p className="text-gray-600 dark:text-gray-300 text-sm mb-4 line-clamp-3">
                      {dataset.description}
                    </p>

                    <div className="flex justify-between items-center">
                      <div className="flex items-center space-x-2">
                        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-300">
                          {dataset.data_type}
                        </span>
                        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-300">
                          {dataset.licensing}
                        </span>
                      </div>
                      
                      <span className="text-xs text-gray-500 dark:text-gray-400">
                        {dataset.source}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12">
                <ArrowTrendingUpIcon className="w-16 h-16 text-gray-300 mx-auto mb-4" />
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">No Popular Datasets</h3>
                <p className="text-gray-600 dark:text-gray-400">No popular datasets found for the selected period.</p>
              </div>
            )}
          </div>
        );

      case 'recommended':
        return (
          <div className="animate-fadeIn">
            <div className="mb-6">
              <p className="text-gray-600 dark:text-gray-400">
                Based on your search patterns and popular datasets in your area of interest.
              </p>
            </div>

            {recommendedLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                {[...Array(8)].map((_, i) => (
                  <div key={i} className="bg-white dark:bg-gray-800 rounded-lg p-6 animate-pulse border">
                    <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded mb-3"></div>
                    <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
                    <div className="h-3 bg-gray-300 dark:bg-gray-600 rounded w-2/3"></div>
                  </div>
                ))}
              </div>
            ) : recommendedData?.recommendations?.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                {recommendedData.recommendations.map((dataset, index) => (
                  <div key={dataset.id} className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-6 hover:shadow-lg hover:border-blue-300 dark:hover:border-blue-600 transition-all group cursor-pointer" onClick={() => navigate(`/dataset/${dataset.id}`)}>
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center">
                        <StarIcon className="w-4 h-4 text-yellow-500 mr-1" />
                        <span className="text-sm font-medium text-gray-500 dark:text-gray-400">
                          Recommended
                        </span>
                      </div>
                      <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400">
                        <span className="bg-yellow-100 dark:bg-yellow-900 px-2 py-1 rounded text-xs font-medium">
                          {dataset.quality_score}% match
                        </span>
                      </div>
                    </div>

                    <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-3 line-clamp-2 group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors">
                      {dataset.title}
                    </h3>

                    <p className="text-gray-600 dark:text-gray-300 text-sm mb-4 line-clamp-3">
                      {dataset.description}
                    </p>

                    <div className="flex justify-between items-center">
                      <div className="flex items-center space-x-2">
                        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-300">
                          {dataset.data_type}
                        </span>
                      </div>
                      
                      <span className="text-xs text-gray-500 dark:text-gray-400">
                        {dataset.source}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12">
                <SparklesIcon className="w-16 h-16 text-gray-300 mx-auto mb-4" />
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">No Recommendations Yet</h3>
                <p className="text-gray-600 dark:text-gray-400">Start exploring datasets to get personalized recommendations.</p>
              </div>
            )}
          </div>
        );

      case 'categories':
        return (
          <div className="animate-fadeIn">
            {categoryLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {[...Array(6)].map((_, i) => (
                  <div key={i} className="bg-white dark:bg-gray-800 rounded-lg p-6 animate-pulse border">
                    <div className="h-8 bg-gray-300 dark:bg-gray-600 rounded mb-4"></div>
                    <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
                    <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-1/2"></div>
                  </div>
                ))}
              </div>
            ) : categoryData ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {Object.entries(categoryData.data_types || {}).map(([category, count]) => (
                  <div key={category} className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-6 hover:shadow-lg hover:border-blue-300 dark:hover:border-blue-600 transition-all cursor-pointer group" onClick={() => navigate(`/explore?data_type=${category}`)}>
                    <div className="flex items-center justify-between mb-4">
                      <h3 className="text-xl font-semibold text-gray-900 dark:text-white capitalize group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors">
                        {category.charAt(0).toUpperCase() + category.slice(1)} Data
                      </h3>
                      <div className="text-2xl font-bold text-blue-600 dark:text-blue-400">
                        {formatNumber(count)}
                      </div>
                    </div>
                    
                    <p className="text-gray-600 dark:text-gray-300 text-sm mb-4">
                      Browse {formatNumber(count)} datasets in the {category} category
                    </p>
                    
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-blue-600 dark:text-blue-400 font-medium group-hover:text-blue-800 dark:group-hover:text-blue-300 transition-colors">
                        Explore {category} →
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        );

      default:
        return null;
    }
  };

  const activeTabData = tabs.find(tab => tab.id === activeTab);

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <SkipNavigation />
      
      {/* Header */}
      <div className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900 dark:text-white flex items-center">
                <MagnifyingGlassIcon className="w-8 h-8 mr-3 text-blue-600 dark:text-blue-400" />
                Discover Datasets
              </h1>
              <p className="mt-2 text-lg text-gray-600 dark:text-gray-400">
                {activeTabData?.description}
              </p>
            </div>
            <div className="flex items-center space-x-4">
              <button
                onClick={() => navigate('/explore?browse=all')}
                className="inline-flex items-center px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-gray-800 group"
              >
                <Squares2X2Icon className="w-5 h-5 mr-2 group-hover:scale-110 transition-transform" />
                Browse All Datasets
                {datasetCount && (
                  <span className="ml-2 bg-blue-500 text-white text-xs px-2 py-1 rounded-full">
                    {datasetCount.toLocaleString()}
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Tab Navigation */}
          <div className="mt-8">
            <nav className="flex space-x-8 overflow-x-auto">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center px-4 py-2 text-sm font-medium rounded-lg whitespace-nowrap transition-colors ${
                    activeTab === tab.id
                      ? 'bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300'
                      : 'text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-700'
                  }`}
                >
                  <tab.icon className="w-5 h-5 mr-2" />
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {renderTabContent()}
      </div>
    </div>
  );
};

export default DiscoveryPage;