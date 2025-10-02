import React, { useState } from 'react';
import { useQuery } from 'react-query';
import apiClient from '../utils/api';
import { 
  ChevronDownIcon, 
  ChevronUpIcon,
  EyeIcon,
  FireIcon,
  PlusIcon,
  MapIcon
} from '@heroicons/react/24/solid';

const PopularLayers = ({ 
  mapBounds, 
  onLayerAdd, 
  className = "",
  limit = 5 
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  // Build bbox parameter from map bounds for spatial filtering
  const bboxParam = mapBounds ? 
    `${mapBounds.west},${mapBounds.south},${mapBounds.east},${mapBounds.north}` : 
    null;

  // Fetch popular datasets for current map area
  const { data: popularData, isLoading } = useQuery(
    ['popularLayers', bboxParam, limit], 
    () => {
      const params = {
        limit,
        period: 'month'
      };
      if (bboxParam) {
        params.bbox = bboxParam;
      }
      return apiClient.get('/datasets/datasets/search/', { params })
        .then(res => res.data);
    },
    { 
      enabled: !!mapBounds,
      staleTime: 300000, // 5 minutes
      refetchOnWindowFocus: false
    }
  );

  const datasets = popularData?.results?.features || [];

  const formatViewCount = (count) => {
    if (count >= 1000000) return `${(count / 1000000).toFixed(1)}M`;
    if (count >= 1000) return `${(count / 1000).toFixed(1)}K`;
    return count?.toString() || '0';
  };

  const handleLayerAdd = (dataset) => {
    if (onLayerAdd) {
      onLayerAdd(dataset.properties || dataset);
    }
  };

  if (!mapBounds) {
    return null;
  }

  return (
    <div className={`${className}`}>
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="flex items-center justify-between w-full p-2 text-xs font-medium text-gray-600 bg-gray-50 rounded border hover:bg-gray-100 transition-colors"
      >
        <div className="flex items-center">
          <MapIcon className="w-3 h-3 mr-2" />
          Popular in This Area
        </div>
        {isExpanded ? (
          <ChevronUpIcon className="w-3 h-3" />
        ) : (
          <ChevronDownIcon className="w-3 h-3" />
        )}
      </button>

      {isExpanded && (
        <div className="mt-2 max-h-48 overflow-y-auto border border-gray-200 rounded bg-white">
          {isLoading ? (
            <div className="p-3 space-y-2">
              {[...Array(3)].map((_, i) => (
                <div key={i} className="flex items-center justify-between p-2 animate-pulse">
                  <div className="flex-1">
                    <div className="h-3 bg-gray-300 rounded mb-1"></div>
                    <div className="h-2 bg-gray-200 rounded w-2/3"></div>
                  </div>
                  <div className="w-6 h-6 bg-gray-300 rounded ml-2"></div>
                </div>
              ))}
            </div>
          ) : datasets.length === 0 ? (
            <div className="p-3 text-xs text-gray-500 text-center">
              <MapIcon className="w-6 h-6 mx-auto mb-2 text-gray-300" />
              No popular datasets found in this area
            </div>
          ) : (
            <div className="divide-y divide-gray-100">
              {datasets.slice(0, limit).map((dataset, index) => {
                const props = dataset.properties || dataset;
                return (
                  <div
                    key={props.id || index}
                    className="flex items-center justify-between p-2 hover:bg-gray-50 group"
                  >
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className="text-xs font-medium text-gray-500">
                          #{index + 1}
                        </span>
                        {index < 3 && (
                          <FireIcon className="w-3 h-3 text-orange-500" />
                        )}
                        <div className="flex items-center text-xs text-gray-500">
                          <EyeIcon className="w-3 h-3 mr-1" />
                          <span>{formatViewCount(props.view_count || 0)}</span>
                        </div>
                      </div>
                      
                      <div className="text-xs font-medium text-gray-900 line-clamp-1 mb-1">
                        {props.title}
                      </div>
                      
                      <div className="flex items-center space-x-2">
                        <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800">
                          {props.data_type || 'unknown'}
                        </span>
                        <span className="text-xs text-gray-500 truncate">
                          {props.source || props.data_source?.name}
                        </span>
                      </div>
                    </div>
                    
                    <button
                      onClick={() => handleLayerAdd(dataset)}
                      className="ml-2 w-6 h-6 rounded bg-blue-600 hover:bg-blue-700 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                      title={`Add ${props.title} to map`}
                    >
                      <PlusIcon className="w-3 h-3" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
          
          {!isLoading && datasets.length > 0 && (
            <div className="p-2 bg-gray-50 border-t border-gray-200">
              <div className="text-xs text-gray-500 text-center">
                Showing {Math.min(datasets.length, limit)} most viewed in map area
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default PopularLayers;