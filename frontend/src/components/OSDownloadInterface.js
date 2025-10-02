import React from 'react';
import { useTheme } from '../contexts/ThemeContext';
import { formatCoordinate, calculateAreaKm2, formatFileSize } from '../utils/geoUtils';
import './OSDownloadInterface.css';

const OSDownloadInterface = ({
  products = [],
  loading = false,
  focusDataset = null,
  totalDatasets = 0,
  currentBounds = null,
  onDownloadAll,
  onDownloadFile,
  onViewAllProducts
}) => {
  const { theme } = useTheme();
  const [selectedFormat, setSelectedFormat] = React.useState('all');


  // Smart download time estimation
  const getSmartDownloadEstimate = (totalSize, fileCount) => {
    if (totalSize === 0) return '0 min';

    // Base download speeds (conservative estimates)
    const speeds = {
      slow: 1 * 1024 * 1024,      // 1 MB/s (mobile/slow connection)
      fast: 8 * 1024 * 1024       // 8 MB/s (good broadband)
    };

    // Add overhead for multiple files (connection setup, processing)
    const overheadSeconds = Math.min(fileCount * 1.5, 30); // Max 30s overhead

    const fastMinutes = Math.ceil((totalSize / speeds.fast + overheadSeconds) / 60);
    const slowMinutes = Math.ceil((totalSize / speeds.slow + overheadSeconds) / 60);

    if (fastMinutes === slowMinutes) {
      return `${fastMinutes} min`;
    }

    return `${fastMinutes}-${slowMinutes} min`;
  };



  // Filter products based on selected format
  const getFilteredProducts = () => {
    if (selectedFormat === 'all') {
      return products;
    }

    return products.map(product => ({
      ...product,
      downloads: product.downloads.filter(download => download.format === selectedFormat)
    })).filter(product => product.downloads.length > 0);
  };

  // Get format options with counts
  const getFormatOptions = () => {
    const formatCounts = {};

    products.forEach(product => {
      product.downloads.forEach(download => {
        formatCounts[download.format] = (formatCounts[download.format] || 0) + 1;
      });
    });

    const sortedFormats = Object.entries(formatCounts)
      .sort(([,a], [,b]) => b - a) // Sort by count descending
      .map(([format, count]) => ({ format, count }));

    return sortedFormats;
  };

  // Calculate download summary information
  const getDownloadSummary = () => {
    const filteredProducts = getFilteredProducts();

    const totalSize = filteredProducts.reduce((sum, product) =>
      sum + product.downloads.reduce((s, download) => s + download.size, 0), 0);

    const totalFiles = filteredProducts.reduce((sum, p) => sum + p.downloads.length, 0);

    const allFormats = [...new Set(filteredProducts.flatMap(product =>
      product.downloads.map(dl => dl.format)
    ))];

    const allGridSquares = [...new Set(filteredProducts.flatMap(product =>
      product.grid_squares || []
    ))];

    // Use the passed currentBounds for area calculation

    return {
      totalSize,
      totalFiles,
      formats: allFormats,
      gridSquares: allGridSquares,
      estimatedTime: getSmartDownloadEstimate(totalSize, totalFiles),
      areaKm2: currentBounds ? calculateAreaKm2(currentBounds) : null,
      formattedBounds: currentBounds ? {
        west: formatCoordinate(currentBounds[0]),
        south: formatCoordinate(currentBounds[1]),
        east: formatCoordinate(currentBounds[2]),
        north: formatCoordinate(currentBounds[3])
      } : null
    };
  };

  // Get tool recommendations based on formats
  const getToolRecommendations = (formats) => {
    const toolMap = {
      'SHP': ['QGIS', 'ArcGIS', 'MapInfo'],
      'GeoPackage': ['QGIS', 'ArcGIS Pro', 'Python'],
      'GML': ['FME', 'ArcGIS', 'QGIS'],
      'TAB': ['MapInfo', 'QGIS'],
      'CSV': ['Excel', 'Python', 'R'],
      'JSON': ['Web browsers', 'Python', 'JavaScript']
    };

    const recommendedTools = new Set();
    formats.forEach(format => {
      const tools = toolMap[format] || ['Most GIS software'];
      tools.forEach(tool => recommendedTools.add(tool));
    });

    return Array.from(recommendedTools).slice(0, 4); // Limit to 4 tools
  };

  const downloadSummary = getDownloadSummary();

  if (loading && products.length === 0) {
    return (
      <div className="os-download-interface-loading">
        <div className="os-download-spinner"></div>
        <p>Searching for OS data in this area...</p>
      </div>
    );
  }

  if (products.length === 0) {
    return (
      <div className="os-download-interface-empty">
        <div className="os-download-empty-icon">📄</div>
        <h3>No OS OpenData Available</h3>
        <p>There are no Ordnance Survey datasets available for this area.</p>
      </div>
    );
  }

  return (
    <div className={`os-download-interface ${theme === 'dark' ? 'dark' : ''} ${theme === 'stealth' ? 'stealth' : ''}`}>

      {/* Action Header */}
      <div className="os-download-interface-header">
        {focusDataset ? (
          <>
            <div className="os-download-focus-info">
              <h3>Downloads for {focusDataset.title}</h3>
              <p>{totalDatasets} files available in this area</p>
            </div>
            <div className="os-download-actions">
              <button
                className="os-download-all-files-btn"
                onClick={onDownloadAll}
                disabled={loading || totalDatasets === 0}
                title={`Download all ${totalDatasets} files for ${focusDataset.title}`}
              >
                Download All Files ({totalDatasets})
              </button>
              <button
                className="os-download-view-all-btn"
                onClick={onViewAllProducts}
                disabled={loading}
              >
                View All OS Data for Area
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="os-download-area-info">
              <h3>OS OpenData Downloads</h3>
              <p>Found {products.length} OS products with data for this area</p>
            </div>
            <div className="os-download-actions">
              <button
                className="os-download-all-files-btn"
                onClick={onDownloadAll}
                disabled={loading || totalDatasets === 0}
                title={`Download all ${totalDatasets} files from all products`}
              >
                Download All Files ({totalDatasets})
              </button>
            </div>
          </>
        )}
      </div>

      {/* Download Summary & Area Intelligence */}
      <div className="os-download-summary">
        <div className="os-summary-grid">
          <div className="os-summary-item">
            <span className="os-summary-label">Total Size:</span>
            <span className="os-summary-value">{formatFileSize(downloadSummary.totalSize)}</span>
          </div>
          <div className="os-summary-item">
            <span className="os-summary-label">Files:</span>
            <span className="os-summary-value">{downloadSummary.totalFiles}</span>
          </div>
          <div className="os-summary-item">
            <span className="os-summary-label">Est. Time:</span>
            <span className="os-summary-value">{downloadSummary.estimatedTime}</span>
          </div>
          {downloadSummary.areaKm2 && (
            <div className="os-summary-item">
              <span className="os-summary-label">Area:</span>
              <span className="os-summary-value">{downloadSummary.areaKm2}</span>
            </div>
          )}
          {downloadSummary.gridSquares.length > 0 && (
            <div className="os-summary-item">
              <span className="os-summary-label">Grid Squares:</span>
              <span className="os-summary-value">{downloadSummary.gridSquares.length}</span>
            </div>
          )}
        </div>

        {downloadSummary.formats.length > 0 && (
          <div className="os-format-info">
            <div className="os-format-filter-section">
              <div className="os-formats">
                <span className="os-formats-label">Formats:</span>
                {downloadSummary.formats.map(format => (
                  <span key={format} className="os-format-badge">{format}</span>
                ))}
              </div>

              <div className="os-format-filter">
                <label htmlFor="format-filter" className="os-filter-label">Filter by format:</label>
                <select
                  id="format-filter"
                  value={selectedFormat}
                  onChange={(e) => setSelectedFormat(e.target.value)}
                  className="os-format-filter-select"
                >
                  <option value="all">All Formats</option>
                  {getFormatOptions().map(({ format }) => (
                    <option key={format} value={format}>
                      {format}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="os-tools-recommendation">
              <span className="os-tools-label">Recommended tools:</span>
              <span className="os-tools-list">
                {getToolRecommendations(downloadSummary.formats).join(', ')}
              </span>
            </div>
          </div>
        )}

        {downloadSummary.gridSquares.length > 0 && (
          <div className="os-grid-coverage">
            <span className="os-grid-label">OS Grid Squares:</span>
            <span className="os-grid-squares">
              {downloadSummary.gridSquares.slice(0, 8).join(', ')}
              {downloadSummary.gridSquares.length > 8 && ` and ${downloadSummary.gridSquares.length - 8} more`}
            </span>
          </div>
        )}

        {downloadSummary.formattedBounds && (
          <div className="os-coordinate-boundaries">
            <span className="os-bounds-label">Coordinate Boundaries:</span>
            <div className="os-bounds-grid">
              <div className="os-bounds-row">
                <span className="os-coord-label">West:</span>
                <span className="os-coord-value">{downloadSummary.formattedBounds.west}</span>
                <span className="os-coord-label">North:</span>
                <span className="os-coord-value">{downloadSummary.formattedBounds.north}</span>
              </div>
              <div className="os-bounds-row">
                <span className="os-coord-label">East:</span>
                <span className="os-coord-value">{downloadSummary.formattedBounds.east}</span>
                <span className="os-coord-label">South:</span>
                <span className="os-coord-value">{downloadSummary.formattedBounds.south}</span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Products List */}
      <div className="os-download-products">
        {getFilteredProducts().map(product => (
          <div key={product.id} className="os-download-product">
            <div className="os-download-product-header">
              <div className="os-download-product-title-section">
                <h4>{product.name}</h4>
                <div className="os-download-product-meta">
                  <span className="os-download-product-version">v{product.version}</span>
                  <span className="os-download-product-count">{product.downloads.length} files</span>
                </div>
              </div>
              <button
                className="os-download-product-all-btn"
                onClick={() => {
                  // Download all files in this product
                  product.downloads.forEach(download => {
                    onDownloadFile(download.url, download.filename);
                  });
                }}
                title={`Download all ${product.downloads.length} files for ${product.name}`}
              >
                Download All ({product.downloads.length})
              </button>
            </div>

            <p className="os-download-product-description">{product.description[0]}</p>

            <div className="os-download-files">
              {product.downloads.map((download, index) => (
                <div key={index} className="os-download-file">
                  <div className="os-download-file-info">
                    <div className="os-download-file-name">{download.filename}</div>
                    <div className="os-download-file-meta">
                      <span className="os-download-file-format">
                        {download.format}
                        {download.subformat && ` (${download.subformat})`}
                      </span>
                      <span className="os-download-file-area">{download.area}</span>
                      <span className="os-download-file-size">{formatFileSize(download.size)}</span>
                      {download.md5 && (
                        <span className="os-download-file-md5" title={`MD5: ${download.md5}`}>
                          🔒 Verified
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    className="os-download-file-btn"
                    onClick={() => onDownloadFile(download.url, download.filename)}
                  >
                    Download
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {loading && products.length > 0 && (
        <div className="os-download-interface-updating">
          <div className="os-download-spinner"></div>
          <p>Updating for new map area...</p>
        </div>
      )}
    </div>
  );
};

export default OSDownloadInterface;