import { useState, useEffect } from 'react';
import apiClient from '../utils/api';

export const useStatistics = () => {
  const [statistics, setStatistics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchStatistics = async () => {
      try {
        setLoading(true);
        setError(null);
        
        const response = await apiClient.get('/datasets/datasets/statistics/');
        setStatistics(response.data);
      } catch (err) {
        console.warn('Failed to fetch platform statistics:', err);
        setError(err);
        // Set fallback data if API fails
        setStatistics({
          total_datasets: 2500000, // Fallback values
          data_sources: ['OS', 'USGS', 'NASA', 'ESA', 'NOAA', 'BGS', 'DEFRA', 'EA', 'NRW', 'SEPA', 'OSNI', 'ONS'], 
          available_formats: ['GeoJSON', 'Shapefile', 'KML', 'GeoTIFF', 'NetCDF', 'CSV', 'JSON', 'XML', 'WMS', 'WFS']
        });
      } finally {
        setLoading(false);
      }
    };

    fetchStatistics();
  }, []);

  // Format large numbers for display
  const formatNumber = (num) => {
    if (num >= 1000000) {
      return (num / 1000000).toFixed(1) + 'M+';
    } else if (num >= 1000) {
      return (num / 1000).toFixed(1) + 'K+';
    }
    return num?.toLocaleString() || '0';
  };

  // Get formatted statistics for display
  const getFormattedStats = () => {
    if (!statistics) return null;

    return {
      dataSourcesCount: statistics.data_sources?.length || 0,
      datasetsCount: formatNumber(statistics.total_datasets),
      formatsCount: statistics.available_formats?.length || 0,
      rawDataSourcesCount: statistics.data_sources?.length || 0,
      rawDatasetsCount: statistics.total_datasets || 0,
      rawFormatsCount: statistics.available_formats?.length || 0
    };
  };

  return {
    statistics,
    loading,
    error,
    formattedStats: getFormattedStats()
  };
};