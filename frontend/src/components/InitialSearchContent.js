import React from 'react';
import { useQuery } from 'react-query';
import { useNavigate } from 'react-router-dom';
import apiClient from '../utils/api';
import MostViewedToday from './MostViewedToday';
import {
  FireIcon,
  SparklesIcon,
  Squares2X2Icon,
  MagnifyingGlassIcon,
  GlobeEuropeAfricaIcon,
  MapIcon,
  ChartBarIcon,
  DocumentTextIcon
} from '@heroicons/react/24/outline';
import {
  FireIcon as FireIconSolid,
  ArrowTrendingUpIcon as ArrowTrendingUpIconSolid,
  StarIcon as StarIconSolid
} from '@heroicons/react/24/solid';

const InitialSearchContent = ({ onSearchSelect }) => {
  const navigate = useNavigate();
  
  // Fetch popular datasets
  const { data: popularData, isLoading: popularLoading } = useQuery(
    'initialPopularDatasets',
    () => apiClient.get('/datasets/datasets/popular/', {
      params: { limit: 6, period: 'week', include_trending: true }
    }).then(res => res.data),
    { staleTime: 300000 }
  );


  // Quick search suggestions
  const searchSuggestions = [
    { query: 'London elevation data', icon: MapIcon, description: 'Digital elevation models for London' },
    { query: 'UK boundaries', icon: GlobeEuropeAfricaIcon, description: 'Administrative boundaries and borders' },
    { query: 'satellite imagery', icon: SparklesIcon, description: 'Recent satellite and aerial imagery' },
    { query: 'climate data global', icon: ChartBarIcon, description: 'Global climate and weather datasets' },
    { query: 'transport networks', icon: DocumentTextIcon, description: 'Roads, railways, and transport data' },
    { query: 'population demographics', icon: Squares2X2Icon, description: 'Census and demographic statistics' }
  ];


  const handleSearchSuggestion = (query) => {
    if (onSearchSelect) {
      onSearchSelect(query);
    } else {
      navigate(`/explore?q=${encodeURIComponent(query)}`);
    }
  };


  const handleDatasetClick = (dataset) => {
    // Navigate to explore page with dataset highlighted on map
    navigate(`/explore?dataset=${dataset.id}&view=map&zoom=auto`);
  };


  const formatNumber = (num) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num?.toString() || '0';
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 pt-12">
      {/* Hero Section */}
      <div className="text-center mb-12">
        <h1 className="text-4xl font-bold text-gradient-brand mb-4" style={{ fontFamily: 'Raleway, sans-serif' }}>
          Welcome to What's Where?
        </h1>
        <p className="text-xl text-gray-600 dark:text-gray-400 mb-8 max-w-3xl mx-auto">
          Discover geospatial datasets from around the world. Search by location, explore by category, or browse trending datasets.
        </p>
      </div>

      {/* Quick Search Suggestions */}
      <div className="mb-12">
        <div className="flex items-center mb-6">
          <MagnifyingGlassIcon className="w-6 h-6" style={{ color: 'var(--brand-accent-2)' }} />
          <h2 className="text-2xl font-semibold text-gray-900 dark:text-white" style={{ fontFamily: 'Raleway, sans-serif' }}>
            Try These <span className="text-gradient-brand">Popular</span> Searches
          </h2>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {searchSuggestions.map((suggestion, index) => (
            <button
              key={index}
              onClick={() => handleSearchSuggestion(suggestion.query)}
              className="text-left p-4 rounded-lg border hover:shadow-md transition-all group hover:border-green-400"
              style={{ 
                background: 'var(--brand-bg-elevated)', 
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 2px rgba(184, 138, 244, 0.05)'
              }}
            >
              <div className="flex items-center mb-2">
                <suggestion.icon className="w-5 h-5 mr-3" style={{ color: 'var(--brand-accent-2)' }} />
                <span className="font-medium group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Open Sans, sans-serif', fontWeight: '500', color: 'var(--brand-fg)' }}>
                  "{suggestion.query}"
                </span>
              </div>
              <p className="text-sm" style={{ color: 'var(--brand-fg-subtle)' }}>
                {suggestion.description}
              </p>
            </button>
          ))}
        </div>
      </div>

      {/* Explore Categories Link */}
      <div className="mb-12 text-center">
        <div className="flex items-center justify-center mb-4">
          <Squares2X2Icon className="w-6 h-6 mr-3" style={{ color: 'var(--brand-accent-3)' }} />
          <h2 className="text-2xl font-semibold" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
            Need <span className="text-gradient-brand">Inspiration?</span>
          </h2>
        </div>
        <p className="text-lg mb-6" style={{ color: 'var(--brand-fg-subtle)' }}>
          Browse our organised categories to discover datasets by type, topic, or access method.
        </p>
        <button
          onClick={() => navigate('/')}
          className="btn-primary text-lg px-8 py-4 inline-flex items-center justify-center group"
        >
          Browse by Category
          <ArrowTrendingUpIconSolid className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" />
        </button>
      </div>

      {/* Popular Datasets */}
      <div className="mb-12">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center">
            <FireIconSolid className="w-6 h-6 mr-3" style={{ color: 'var(--brand-accent-3)' }} />
            <h2 className="text-2xl font-semibold text-gray-900 dark:text-white" style={{ fontFamily: 'Raleway, sans-serif' }}>
              <span className="text-gradient-brand">Popular</span> This Week
            </h2>
          </div>
          <button
            onClick={() => navigate('/discover')}
            className="text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 text-sm font-medium flex items-center"
          >
            View all trending
            <ArrowTrendingUpIconSolid className="w-4 h-4 ml-1" />
          </button>
        </div>
        
        {popularLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {[...Array(6)].map((_, i) => (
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
        ) : popularData?.popular_datasets?.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {popularData.popular_datasets.slice(0, 6).map((dataset, index) => (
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
                    <span className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold mr-2" style={{ background: 'var(--brand-accent-3)', color: 'var(--brand-bg)' }}>
                      {index + 1}
                    </span>
                    <span className="text-xs font-medium uppercase" style={{ color: 'var(--brand-fg-subtle)' }}>
                      {dataset.data_type}
                    </span>
                  </div>
                  {dataset.popularity_metrics?.total_views && (
                    <div className="flex items-center text-xs text-gray-500 dark:text-gray-400">
                      <StarIconSolid className="w-3 h-3 mr-1" />
                      {formatNumber(dataset.popularity_metrics.total_views)}
                    </div>
                  )}
                </div>

                <h3 className="text-lg font-semibold mb-3 line-clamp-2 group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                  {dataset.title}
                </h3>

                <p className="text-sm mb-4 line-clamp-2" style={{ color: 'var(--brand-fg-subtle)' }}>
                  {dataset.description}
                </p>

                <div className="flex justify-between items-center">
                  <div className="flex items-center space-x-2">
                    <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium" style={{ background: 'var(--brand-accent-2)', color: 'var(--brand-bg)', opacity: 0.9 }}>
                      {dataset.licensing || 'Various'}
                    </span>
                  </div>
                  
                  <span className="text-xs" style={{ color: 'var(--brand-fg-subtle)' }}>
                    {dataset.source}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-center py-8">
            <FireIcon className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500 dark:text-gray-400">No popular datasets available</p>
          </div>
        )}
      </div>

      {/* Most Viewed Today */}
      <div className="mb-12">
        <MostViewedToday limit={6} />
      </div>

      {/* Getting Started Tips */}
      <div className="rounded-lg p-6 mb-8" style={{ background: 'linear-gradient(135deg, rgba(184, 138, 244, 0.03), rgba(155, 177, 214, 0.03))' }}>
        <div className="flex items-center mb-4">
          <SparklesIcon className="w-6 h-6 mr-3" style={{ color: 'var(--brand-accent-1)' }} />
          <h3 className="text-lg font-semibold" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
            Getting Started Tips
          </h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div className="flex items-start">
            <div className="w-2 h-2 rounded-full mt-2 mr-3 flex-shrink-0" style={{ background: 'var(--brand-accent-2)' }}></div>
            <div>
              <span className="font-medium" style={{ fontFamily: 'Open Sans, sans-serif', fontWeight: '600', color: 'var(--brand-fg)' }}>Search by location:</span>
              <span style={{ color: 'var(--brand-fg-subtle)' }}> Try "London", "Tokyo", or coordinates like "51.5074, -0.1278"</span>
            </div>
          </div>
          <div className="flex items-start">
            <div className="w-2 h-2 rounded-full mt-2 mr-3 flex-shrink-0" style={{ background: 'var(--brand-accent-2)' }}></div>
            <div>
              <span className="font-medium" style={{ fontFamily: 'Open Sans, sans-serif', fontWeight: '600', color: 'var(--brand-fg)' }}>Filter by type:</span>
              <span style={{ color: 'var(--brand-fg-subtle)' }}> Use sidebar filters to narrow down by format, licence, or quality</span>
            </div>
          </div>
          <div className="flex items-start">
            <div className="w-2 h-2 rounded-full mt-2 mr-3 flex-shrink-0" style={{ background: 'var(--brand-accent-2)' }}></div>
            <div>
              <span className="font-medium" style={{ fontFamily: 'Open Sans, sans-serif', fontWeight: '600', color: 'var(--brand-fg)' }}>View modes:</span>
              <span style={{ color: 'var(--brand-fg-subtle)' }}> Switch between cards, table, and map views to explore data</span>
            </div>
          </div>
          <div className="flex items-start">
            <div className="w-2 h-2 rounded-full mt-2 mr-3 flex-shrink-0" style={{ background: 'var(--brand-accent-2)' }}></div>
            <div>
              <span className="font-medium" style={{ fontFamily: 'Open Sans, sans-serif', fontWeight: '600', color: 'var(--brand-fg)' }}>Download options:</span>
              <span style={{ color: 'var(--brand-fg-subtle)' }}> Look for OS and OSM download buttons for area-specific data</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default InitialSearchContent;
