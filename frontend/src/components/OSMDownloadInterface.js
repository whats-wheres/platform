import React from 'react';
import { useTheme } from '../contexts/ThemeContext';
import './OSMDownloadInterface.css';

const OSMDownloadInterface = ({
  downloadOptions = [],
  currentBounds = null
}) => {
  const { theme } = useTheme();

  const formatBounds = (bounds) => {
    if (!bounds || bounds.length !== 4) return '';
    const [west, south, east, north] = bounds;
    return `W: ${west.toFixed(4)}°, S: ${south.toFixed(4)}°, E: ${east.toFixed(4)}°, N: ${north.toFixed(4)}°`;
  };

  return (
    <div className={`osm-download-interface ${theme === 'dark' ? 'dark' : ''} ${theme === 'stealth' ? 'stealth' : ''}`}>

      {/* Header */}
      <div className="osm-download-interface-header">
        <div className="osm-download-area-info">
          <h3>OpenStreetMap Download Options</h3>
          <p>Choose a download method based on your area size and requirements</p>
          {currentBounds && (
            <div className="osm-download-bounds">
              <span className="osm-bounds-label">Current area:</span>
              <span className="osm-bounds-value">{formatBounds(currentBounds)}</span>
            </div>
          )}
        </div>
      </div>

      {/* Download Options */}
      <div className="osm-download-options">
        {downloadOptions.map((option, index) => (
          <div key={index} className={`osm-download-option ${option.recommended ? 'recommended' : ''}`}>
            <div className="osm-download-option-header">
              <h4>{option.name}</h4>
              {option.recommended && (
                <span className="osm-download-badge">Recommended</span>
              )}
            </div>

            <p className="osm-download-option-description">{option.description}</p>

            <div className="osm-download-option-meta">
              <div className="osm-download-format">
                <span className="osm-meta-label">Format:</span>
                <span className="osm-meta-value">{option.format}</span>
              </div>
              {option.note && (
                <div className="osm-download-note">
                  <span className="osm-note-icon">ℹ️</span>
                  <span className="osm-note-text">{option.note}</span>
                </div>
              )}
            </div>

            <a
              href={option.url}
              target="_blank"
              rel="noopener noreferrer"
              className="osm-download-option-btn"
              onClick={(e) => {
                e.stopPropagation();
              }}
            >
              Open Service
              {option.external && (
                <svg className="osm-external-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                </svg>
              )}
            </a>
          </div>
        ))}
      </div>

      {/* Footer */}
      <div className="osm-download-interface-footer">
        <div className="osm-download-license">
          <div className="osm-license-icon">📄</div>
          <div className="osm-license-text">
            <p><strong>OpenStreetMap License</strong></p>
            <p>OpenStreetMap data is © OpenStreetMap contributors, available under the Open Database License (ODbL)</p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default OSMDownloadInterface;