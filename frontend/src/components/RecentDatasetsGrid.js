import React from 'react';
import { motion } from 'framer-motion';
import { GlobeAltIcon } from '@heroicons/react/24/outline';
import DatasetCard from './DatasetCard';

const safeGetId = (dataset, fallbackIndex) => {
  return dataset?.id ?? `dataset-${fallbackIndex ?? `unknown-${Math.random().toString(36).substr(2, 9)}`}`;
};


const MOTION_VARIANTS = {
  staggerContainer: {
    hidden: {},
    visible: {
      transition: {
        staggerChildren: 0.1
      }
    }
  },
  fadeInUp: {
    hidden: { opacity: 0, y: 20, scale: 0.95 },
    visible: { opacity: 1, y: 0, scale: 1 }
  }
};

const RecentDatasetsGrid = ({ datasets, isLoading, error }) => {
  if (error) {
    return (
      <motion.div 
        className="text-center py-12"
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        viewport={{ once: true }}
      >
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-6 max-w-md mx-auto">
          <h3 className="text-lg font-semibold text-red-800 dark:text-red-200 mb-2">
            Unable to load recent datasets
          </h3>
          <p className="text-red-600 dark:text-red-300 text-sm">
            Please try again later or check your connection.
          </p>
        </div>
      </motion.div>
    );
  }

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="card-hover p-6 rounded-xl animate-pulse" data-testid="skeleton-card">
            <div className="flex items-start justify-between mb-4">
              <div className="flex-1">
                <div className="h-6 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
                <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded mb-2"></div>
                <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-2/3"></div>
              </div>
              <div className="w-3 h-3 bg-gray-300 dark:bg-gray-600 rounded-full ml-3 mt-1"></div>
            </div>
            <div className="flex flex-wrap items-center gap-2 mb-4">
              <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-20"></div>
              <div className="h-5 bg-gray-300 dark:bg-gray-600 rounded w-16"></div>
            </div>
            <div className="flex justify-between items-center">
              <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-24"></div>
              <div className="h-4 bg-gray-300 dark:bg-gray-600 rounded w-20"></div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  // Handle both array format and FeatureCollection format
  const getResultsArray = (datasets) => {
    if (!datasets || !datasets.results) return [];
    
    // If results is already an array, use it directly
    if (Array.isArray(datasets.results)) {
      return datasets.results;
    }
    
    // If results is a FeatureCollection, extract features
    if (datasets.results.type === 'FeatureCollection' && Array.isArray(datasets.results.features)) {
      return datasets.results.features;
    }
    
    return [];
  };

  const resultsArray = getResultsArray(datasets);
  
  if (resultsArray.length === 0) {
    return (
      <motion.div 
        className="text-center py-12"
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        viewport={{ once: true }}
      >
        <GlobeAltIcon className="w-16 h-16 text-gray-300 mx-auto mb-4" />
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">No Recent Datasets</h3>
        <p className="text-gray-600 dark:text-gray-400">No recent datasets are available at the moment.</p>
      </motion.div>
    );
  }

  return (
    <motion.div 
      className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8"
      variants={MOTION_VARIANTS.staggerContainer}
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true }}
    >
      {resultsArray.slice(0, 6).map((dataset, index) => (
        <DatasetCard
          key={safeGetId(dataset, index)}
          dataset={dataset}
          index={index}
          variants={MOTION_VARIANTS.fadeInUp}
        />
      ))}
    </motion.div>
  );
};

export default RecentDatasetsGrid;