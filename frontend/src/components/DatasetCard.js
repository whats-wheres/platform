import React from 'react';
import { motion } from 'framer-motion';
import { GlobeAltIcon, ArrowRightIcon } from '@heroicons/react/24/outline';
import { useNavigate } from 'react-router-dom';

const getDatasetColour = (dataType) => {
  switch (dataType) {
    case 'vector':
      return 'bg-green-400';
    case 'raster':
      return 'bg-red-400';
    default:
      return 'bg-blue-400';
  }
};

const safeFormatDate = (dateValue) => {
  if (!dateValue) return 'Unknown';
  try {
    const date = new Date(dateValue);
    if (isNaN(date.getTime())) return 'Unknown';
    
    return date.toLocaleDateString('en-GB', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  } catch (error) {
    console.warn('Date formatting error:', error);
    return 'Unknown';
  }
};

const safeGetProperty = (obj, property, fallback = '') => {
  // Handle GeoJSON Feature structure where properties are nested
  if (obj?.properties && obj.properties[property] !== undefined) {
    return obj.properties[property];
  }
  // Handle flat structure or direct property access
  return obj?.[property] || fallback;
};

const safeGetNestedProperty = (obj, path, fallback = '') => {
  // Handle GeoJSON Feature structure
  const properties = obj?.properties || obj;
  const pathParts = path.split('.');
  let current = properties;
  
  for (const part of pathParts) {
    if (current?.[part] === undefined) {
      return fallback;
    }
    current = current[part];
  }
  
  return current || fallback;
};

const DatasetCard = ({ dataset, index, variants, onClick }) => {
  const navigate = useNavigate();
  
  const handleClick = () => {
    // If custom onClick is provided, use it; otherwise navigate to explore page
    if (onClick) {
      onClick();
    } else {
      const title = safeGetProperty(dataset, 'title', '');
      const source = safeGetNestedProperty(dataset, 'data_source.name', '');
      
      // Create a search query that will likely return this dataset
      const searchQuery = title || source || 'dataset';
      navigate(`/explore?q=${encodeURIComponent(searchQuery)}`);
    }
  };
  
  return (
    <motion.div 
      className="card-hover p-6 rounded-xl cursor-pointer group"
      variants={variants}
      whileHover={{ y: -8, transition: { duration: 0.2 } }}
      onClick={handleClick}
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1">
          <h3 className="heading-6 mb-2 line-clamp-2">
            {safeGetProperty(dataset, 'title', 'Untitled Dataset')}
          </h3>
          <p className="text-muted text-sm mb-3 line-clamp-2 font-secondary">
            {safeGetProperty(dataset, 'description', 'No description available')}
          </p>
        </div>
        <div className={`w-3 h-3 rounded-full ml-3 mt-1 ${getDatasetColour(safeGetProperty(dataset, 'data_type'))}`}></div>
      </div>
      
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted mb-4">
        <span className="flex items-center">
          <GlobeAltIcon className="w-4 h-4 mr-1" />
          {safeGetNestedProperty(dataset, 'data_source.name', 'Unknown Source')}
        </span>
        {safeGetProperty(dataset, 'data_type') && (
          <span className="px-2 py-1 text-xs rounded uppercase font-medium" style={{ backgroundColor: 'var(--brand-bg-elevated)', colour: 'var(--brand-accent-3)' }}>
            {safeGetProperty(dataset, 'data_type')}
          </span>
        )}
      </div>
      
      <div className="flex justify-between items-center">
        <span className="text-sm text-muted">
          Updated: {safeFormatDate(safeGetProperty(dataset, 'last_updated'))}
        </span>
        <div className="text-brand-accent-2 hover:text-brand-accent-3 font-medium text-sm flex items-center transition-colours">
          View Dataset
          <ArrowRightIcon className="ml-1 h-4 w-4 transition-transform group-hover:translate-x-1" />
        </div>
      </div>
    </motion.div>
  );
};

export default DatasetCard;