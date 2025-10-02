import React from 'react';
import { useTheme } from '../contexts/ThemeContext';
import OSDownloads from './OSDownloads';
import OSMDownloads from './OSMDownloads';
import './MobileActionBar.css';

const MobileActionBar = ({
  bounds,
  searchResults = [],
  selectedFilters = {},
  focusDataset = null,
  className = ''
}) => {
  const { theme } = useTheme();

  // Check if we should show any download options
  const hasOSData = searchResults.some(result =>
    result.data_source?.name === 'Ordnance Survey' ||
    result.source === 'Ordnance Survey' ||
    result.data_source?.name?.includes('OS') ||
    result.source?.includes('OS')
  );

  const hasOSMData = searchResults.some(result =>
    result.data_source?.name?.toLowerCase().includes('openstreetmap') ||
    result.source?.toLowerCase().includes('openstreetmap') ||
    result.data_source?.name?.toLowerCase().includes('osm') ||
    result.source?.toLowerCase().includes('osm')
  );

  // Don't render if no relevant data sources
  if (!hasOSData && !hasOSMData && !bounds) {
    return null;
  }

  return (
    <div className={`mobile-action-bar ${theme === 'dark' ? 'dark' : ''} ${theme === 'stealth' ? 'stealth' : ''} ${className}`}>
      <div className="mobile-action-bar-content">
        <div className="mobile-action-buttons">
          <OSDownloads
            bounds={bounds}
            searchResults={searchResults}
            selectedFilters={selectedFilters}
            focusDataset={focusDataset}
            isMobile={true}
          />
          <OSMDownloads
            bounds={bounds}
            searchResults={searchResults}
            selectedFilters={selectedFilters}
            isMobile={true}
          />
        </div>
      </div>
    </div>
  );
};

export default MobileActionBar;