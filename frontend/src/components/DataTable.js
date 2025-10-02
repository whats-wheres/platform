import React, { useState, useMemo, useCallback } from 'react';
import PropTypes from 'prop-types';
import {
  getLicensingDisplayName,
  getLicensingColour,
  getPricingDisplayName,
  getPricingColour,
  getAccessRequirementsDisplayName,
  getAccessRequirementsColour
} from '../utils/licensingUtils';

const DataTable = ({
  datasets = [],
  onDatasetClick,
  loading = false,
  currentPage = 1,
  totalPages = 1,
  itemsPerPage = 20,
  onPageChange,
  onItemsPerPageChange,
  onSort,
  sortField = '',
  sortDirection = 'desc',
  className = ''
}) => {
  // Default columns based on user's selection
  const defaultVisibleColumns = {
    title: true,           // Dataset Title ✓
    data_type: true,       // Data Type ✓
    data_source: true,     // Data Source ✓
    licensing: true,       // License ✓
    quality_score: true,   // Quality ✓
    formats_available: true, // Formats ✓
    access_method: true,   // Access ✓
    updated_at: false,     // Last Updated ✗
    spatial_coverage: false, // Coverage Area ✗
    temporal_coverage: false, // Time Period ✗
    file_size: false       // Size ✗
  };

  const [visibleColumns, setVisibleColumns] = useState(() => {
    // Try to load from localStorage, fallback to defaults
    const saved = localStorage.getItem('dataTable_visibleColumns');
    return saved ? JSON.parse(saved) : defaultVisibleColumns;
  });

  const [selectedRows, setSelectedRows] = useState(new Set());

  // Column definitions with metadata
  const columns = useMemo(() => [
    {
      key: 'title',
      label: 'Dataset Title',
      sortable: true,
      minWidth: 200,
      priority: 1, // Higher priority = more important to show fully
      render: (dataset) => (
        <div className="flex items-start">
          <div className="flex-1 min-w-0">
            <button
              onClick={() => onDatasetClick?.(dataset)}
              className="text-left w-full"
            >
              <div className="font-medium text-theme-primary hover:text-brand-accent-1 transition-colors text-sm break-words">
                {dataset.title}
              </div>
              <div className="text-xs text-theme-secondary mt-1 break-words">
                {dataset.description}
              </div>
            </button>
          </div>
        </div>
      )
    },
    {
      key: 'data_type',
      label: 'Data Type',
      sortable: true,
      minWidth: 80,
      priority: 3,
      render: (dataset) => (
        <div className="flex items-center">
          <div className={`w-2 h-2 rounded-full mr-2 ${
            dataset.data_type === 'vector' ? 'bg-green-400' :
            dataset.data_type === 'raster' ? 'bg-red-400' :
            dataset.data_type === 'timeseries' ? 'bg-amber-400' :
            dataset.data_type === '3d' ? 'bg-violet-400' : 'bg-blue-400'
          }`}></div>
          <span className="text-xs font-medium text-theme-primary capitalize">
            {dataset.data_type}
          </span>
        </div>
      )
    },
    {
      key: 'data_source',
      label: 'Data Source',
      sortable: true,
      minWidth: 120,
      priority: 2,
      render: (dataset) => (
        <div className="text-xs text-theme-secondary">
          <div className="font-medium">{dataset.data_source?.name || dataset.source}</div>
          {dataset.data_holder && (
            <div className="text-theme-secondary mt-1">{dataset.data_holder}</div>
          )}
        </div>
      )
    },
    {
      key: 'licensing',
      label: 'Access Info',
      sortable: true,
      minWidth: 160,
      priority: 2.5,
      render: (dataset) => {
        return (
          <div className="flex flex-col gap-1 min-w-0">
            {/* Pricing */}
            <span className={`px-2 py-1 rounded-full text-xs font-medium whitespace-nowrap ${getPricingColour(dataset.pricing)}`}>
              {getPricingDisplayName(dataset.pricing)}
            </span>

            {/* Access Requirements */}
            <span className={`px-2 py-1 rounded-full text-xs font-medium whitespace-nowrap ${getAccessRequirementsColour(dataset.access_requirements)}`}>
              {getAccessRequirementsDisplayName(dataset.access_requirements)}
            </span>

            {/* Legal License (smaller, subtle) */}
            <span className={`px-1.5 py-0.5 rounded text-xs font-normal border whitespace-nowrap ${getLicensingColour(dataset.licensing)}`}>
              {getLicensingDisplayName(dataset.licensing)}
            </span>
          </div>
        );
      }
    },
    {
      key: 'quality_score',
      label: 'Quality',
      sortable: true,
      minWidth: 70,
      priority: 4,
      render: (dataset) => {
        if (!dataset.quality_score) return <span className="text-xs text-theme-secondary">—</span>;
        const score = dataset.quality_score;
        const color = score >= 80 ? 'text-green-600' : score >= 60 ? 'text-amber-600' : 'text-red-600';
        return (
          <div className="flex items-center">
            <span className={`text-xs font-medium ${color}`}>
              {Math.round(score)}
            </span>
            <div className="ml-2 w-8 h-1.5 bg-slate-200 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full ${
                  score >= 80 ? 'bg-green-500' : score >= 60 ? 'bg-amber-500' : 'bg-red-500'
                }`}
                style={{ width: `${score}%` }}
              />
            </div>
          </div>
        );
      }
    },
    {
      key: 'formats_available',
      label: 'Formats',
      sortable: false,
      minWidth: 120,
      priority: 3,
      render: (dataset) => (
        <div className="flex flex-wrap gap-1">
          {(dataset.endpoints?.map(e => e.formats_available).flat() ||
            dataset.formats_available ||
            []).slice(0, 3).map(format => (
            <span key={format} className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-500/20 text-blue-300 border border-blue-500/30">
              {format}
            </span>
          ))}
          {(dataset.endpoints?.map(e => e.formats_available).flat() ||
            dataset.formats_available ||
            []).length > 3 && (
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-500/20 text-gray-300 border border-gray-500/30">
              +{(dataset.endpoints?.map(e => e.formats_available).flat() ||
                dataset.formats_available ||
                []).length - 3}
            </span>
          )}
        </div>
      )
    },
    {
      key: 'updated_at',
      label: 'Last Updated',
      sortable: true,
      minWidth: 90,
      priority: 5,
      render: (dataset) => {
        if (!dataset.updated_at) return <span className="text-xs text-theme-secondary">Unknown</span>;
        const date = new Date(dataset.updated_at);
        const now = new Date();
        const diffTime = Math.abs(now - date);
        const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
        
        let timeAgo;
        if (diffDays === 1) timeAgo = '1 day ago';
        else if (diffDays < 7) timeAgo = `${diffDays} days ago`;
        else if (diffDays < 30) timeAgo = `${Math.ceil(diffDays / 7)} weeks ago`;
        else if (diffDays < 365) timeAgo = `${Math.ceil(diffDays / 30)} months ago`;
        else timeAgo = `${Math.ceil(diffDays / 365)} years ago`;

        return (
          <div className="text-xs">
            <div className="text-theme-secondary">{date.toLocaleDateString()}</div>
            <div className="text-theme-secondary">{timeAgo}</div>
          </div>
        );
      }
    },
    {
      key: 'spatial_coverage',
      label: 'Coverage Area',
      sortable: true,
      minWidth: 100,
      priority: 6,
      render: (dataset) => (
        <div className="text-xs text-theme-secondary">
          {dataset.coverage?.area_description ||
           dataset.spatial_coverage ||
           dataset.coverage_area ||
           'Coverage not specified'}
        </div>
      )
    },
    {
      key: 'temporal_coverage',
      label: 'Time Period',
      sortable: false,
      minWidth: 110,
      priority: 6,
      render: (dataset) => {
        if (!dataset.temporal_start && !dataset.temporal_end) {
          return <span className="text-xs text-theme-secondary">No time period specified</span>;
        }

        const start = dataset.temporal_start ? new Date(dataset.temporal_start).getFullYear() : null;
        const end = dataset.temporal_end ? new Date(dataset.temporal_end).getFullYear() : null;

        let displayText = '';
        if (start && end) {
          displayText = start === end ? `${start}` : `${start}—${end}`;
        } else if (start) {
          displayText = `From ${start}`;
        } else if (end) {
          displayText = `Until ${end}`;
        }

        return (
          <div className="text-xs text-theme-secondary">
            {displayText}
          </div>
        );
      }
    },
    {
      key: 'file_size',
      label: 'Size',
      sortable: true,
      minWidth: 70,
      priority: 7,
      render: (dataset) => {
        // Try to get file size from endpoints or direct field
        const size = dataset.file_size ||
                    dataset.endpoints?.find(e => e.file_size)?.file_size ||
                    null;

        if (!size) return <span className="text-xs text-theme-secondary">Size not available</span>;
        const formatted = size > 1024 * 1024 * 1024 
          ? `${(size / (1024 * 1024 * 1024)).toFixed(1)} GB`
          : size > 1024 * 1024
          ? `${(size / (1024 * 1024)).toFixed(1)} MB`
          : `${(size / 1024).toFixed(1)} KB`;
        return <span className="text-xs text-theme-secondary">{formatted}</span>;
      }
    },
    {
      key: 'access_method',
      label: 'Access',
      sortable: false,
      minWidth: 90,
      priority: 3,
      render: (dataset) => {
        const methods = [];

        // Check endpoints array for access methods
        if (dataset.endpoints) {
          dataset.endpoints.forEach(endpoint => {
            if (endpoint.method && !methods.includes(endpoint.method.toUpperCase())) {
              methods.push(endpoint.method.toUpperCase());
            }
          });
        }

        // Fallback to direct fields
        if (methods.length === 0) {
          if (dataset.api_endpoint) methods.push('API');
          if (dataset.download_url) methods.push('Download');
          if (dataset.wms_url) methods.push('WMS');
          if (dataset.wfs_url) methods.push('WFS');
        }

        if (methods.length === 0) {
          return <span className="text-xs text-theme-secondary">No access methods</span>;
        }

        return (
          <div className="flex flex-wrap gap-1">
            {methods.slice(0, 2).map(method => {
              // Enhanced method display with descriptions
              const getMethodInfo = (method) => {
                const methodLower = method.toLowerCase();
                switch(methodLower) {
                  case 'api':
                    return {
                      label: 'API',
                      description: 'Programmatic access for developers',
                      style: 'bg-green-500/20 text-green-300 border-green-500/30'
                    };
                  case 'download':
                    return {
                      label: 'Download',
                      description: 'Direct file download',
                      style: 'bg-purple-500/20 text-purple-300 border-purple-500/30'
                    };
                  case 'wms':
                    return {
                      label: 'Map Service',
                      description: 'Web Map Service - view as map layers',
                      style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                    };
                  case 'wfs':
                    return {
                      label: 'Feature Service',
                      description: 'Web Feature Service - download vector features',
                      style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                    };
                  case 'wcs':
                    return {
                      label: 'Coverage Service',
                      description: 'Web Coverage Service - download raster data',
                      style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                    };
                  case 'wmts':
                    return {
                      label: 'Tile Service',
                      description: 'Web Map Tile Service - fast map display',
                      style: 'bg-orange-500/20 text-orange-300 border-orange-500/30'
                    };
                  case 'ogcapi':
                    return {
                      label: 'OGC API',
                      description: 'Modern OGC API standard',
                      style: 'bg-blue-500/20 text-blue-300 border-blue-500/30'
                    };
                  default:
                    return {
                      label: method,
                      description: `${method} access method`,
                      style: 'bg-blue-500/20 text-blue-300 border-blue-500/30'
                    };
                }
              };

              const methodInfo = getMethodInfo(method);

              return (
                <span
                  key={method}
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${methodInfo.style}`}
                  title={methodInfo.description}
                >
                  {methodInfo.label}
                </span>
              );
            })}
            {methods.length > 2 && (
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-500/20 text-gray-300 border border-gray-500/30">
                +{methods.length - 2}
              </span>
            )}
          </div>
        );
      }
    }
  ], [onDatasetClick]);

  // Create a stable sorted order for the dropdown (only calculated once on mount)
  const dropdownColumnOrder = useMemo(() => {
    return [...columns].sort((a, b) => {
      // Sort based on default visibility state, not current state
      const aSelected = defaultVisibleColumns[a.key];
      const bSelected = defaultVisibleColumns[b.key];
      if (aSelected && !bSelected) return -1;
      if (!aSelected && bSelected) return 1;
      return 0; // Keep original order within each group
    });
  }, [columns]);

  // Filter visible columns
  const visibleColumnsArray = useMemo(() =>
    columns.filter(col => visibleColumns[col.key]),
    [columns, visibleColumns]
  );

  // Calculate dynamic column widths
  const calculateColumnWidths = useMemo(() => {
    const visibleCols = visibleColumnsArray;
    if (visibleCols.length === 0) return {};

    // More conservative width calculation to prevent overflow
    const checkboxWidth = 5; // 5% for checkbox
    const paddingBuffer = 2; // 2% buffer for padding and borders
    const contentWidth = 100 - checkboxWidth - paddingBuffer; // 93% for content

    // Calculate total minimum width needed
    const totalMinWidth = visibleCols.reduce((sum, col) => sum + col.minWidth, 0);

    // Calculate weights based on priority (lower priority number = higher weight)
    const priorityWeights = visibleCols.map(col => {
      switch(col.priority) {
        case 1: return 3.0; // Title gets more space
        case 2: return 2.0; // Data Source gets good space
        case 2.5: return 1.8; // Access Info gets good space due to badge content
        case 3: return 1.5; // Data Type, Formats, Access get standard space
        case 4: return 1.2; // Quality gets slightly less
        case 5: return 1.0; // Updated gets minimal
        case 6: return 1.0; // Coverage, Time Period get minimal
        case 7: return 0.8; // Size gets least
        default: return 1.0;
      }
    });

    const totalWeight = priorityWeights.reduce((sum, weight) => sum + weight, 0);

    // Assign widths based on weights with better overflow handling
    const widths = {};
    const minColumnWidth = Math.min(8, contentWidth / visibleCols.length); // Adaptive minimum

    visibleCols.forEach((col, index) => {
      const weight = priorityWeights[index];
      let percentage = (weight / totalWeight) * contentWidth;

      // Ensure minimum width but cap total to prevent overflow
      percentage = Math.max(percentage, minColumnWidth);

      // If we have too many columns, scale down proportionally
      if (visibleCols.length > 8) {
        percentage = percentage * 0.8; // Reduce by 20% for many columns
      }

      widths[col.key] = `${Math.min(percentage, contentWidth / visibleCols.length * 2)}%`;
    });

    return widths;
  }, [visibleColumnsArray]);

  // Handle column visibility toggle
  const toggleColumn = useCallback((columnKey) => {
    setVisibleColumns(prev => {
      const newVisibleColumns = {
        ...prev,
        [columnKey]: !prev[columnKey]
      };
      // Save to localStorage for persistence
      localStorage.setItem('dataTable_visibleColumns', JSON.stringify(newVisibleColumns));
      return newVisibleColumns;
    });
  }, []);

  // Handle row selection
  const toggleRowSelection = useCallback((datasetId) => {
    setSelectedRows(prev => {
      const newSelection = new Set(prev);
      if (newSelection.has(datasetId)) {
        newSelection.delete(datasetId);
      } else {
        newSelection.add(datasetId);
      }
      return newSelection;
    });
  }, []);

  const selectAllRows = useCallback(() => {
    setSelectedRows(new Set(datasets.map(d => d.id)));
  }, [datasets]);

  const clearSelection = useCallback(() => {
    setSelectedRows(new Set());
  }, []);

  // Handle sorting
  const handleSort = useCallback((field) => {
    const newDirection = 
      sortField === field && sortDirection === 'asc' ? 'desc' : 'asc';
    onSort?.(field, newDirection);
  }, [sortField, sortDirection, onSort]);

  if (loading) {
    return (
      <div className="bg-theme-secondary rounded-lg shadow-lg border border-theme p-8">
        <div className="flex items-center justify-center">
          <div className="w-8 h-8 border-2 border-brand-accent-3 border-t-transparent rounded-full animate-spin mr-3"></div>
          <span className="text-theme-secondary">Loading dataset table...</span>
        </div>
      </div>
    );
  }

  return (
    <div className={`bg-theme-secondary rounded-lg shadow-lg border border-theme overflow-hidden max-w-full ${className}`}>
      {/* Table Header */}
      <div className="px-6 py-4 border-b border-theme bg-theme-primary">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4">
            <h3 className="text-lg font-semibold text-theme-primary">
              Dataset Results ({datasets.length})
            </h3>
            {selectedRows.size > 0 && (
              <div className="flex items-center space-x-2 text-sm text-theme-secondary">
                <span>{selectedRows.size} selected</span>
                <button
                  onClick={clearSelection}
                  className="text-brand-accent-3 hover:text-brand-accent-1 transition-colors"
                >
                  Clear
                </button>
              </div>
            )}
          </div>
          
          {/* Column visibility controls */}
          <div className="relative">
            <details className="relative">
              <summary className="flex items-center px-3 py-1.5 text-sm text-theme-primary bg-theme-secondary border border-theme rounded hover:bg-theme-primary/30 cursor-pointer transition-colors">
                Columns
                <svg className="w-4 h-4 ml-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </summary>
              <div className="absolute right-0 mt-1 w-48 bg-theme-secondary border border-theme rounded-lg shadow-xl z-10">
                <div className="p-3 space-y-2">
                  {dropdownColumnOrder.map(col => (
                    <label key={col.key} className="flex items-center text-sm text-theme-primary hover:text-brand-accent-1 cursor-pointer transition-colors">
                      <input
                        type="checkbox"
                        checked={visibleColumns[col.key]}
                        onChange={() => toggleColumn(col.key)}
                        className="w-4 h-4 text-brand-accent-3 bg-theme-secondary border-theme rounded focus:ring-brand-accent-3 focus:ring-2 mr-2"
                      />
                      {col.label}
                    </label>
                  ))}
                </div>
              </div>
            </details>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-hidden w-full">
        <table className="w-full table-fixed divide-y divide-theme" style={{ tableLayout: 'fixed' }}>
          <thead className="bg-theme-primary">
            <tr>
              <th scope="col" className="px-4 py-3" style={{ width: '5%' }}>
                <input
                  type="checkbox"
                  checked={selectedRows.size === datasets.length && datasets.length > 0}
                  onChange={selectedRows.size === datasets.length ? clearSelection : selectAllRows}
                  className="w-4 h-4 text-brand-accent-3 bg-theme-secondary border-theme rounded focus:ring-brand-accent-3 focus:ring-2"
                />
              </th>
              {visibleColumnsArray.map(column => (
                <th
                  key={column.key}
                  scope="col"
                  className="px-4 py-3 text-left text-xs font-medium text-theme-secondary tracking-wider"
                  style={{ width: calculateColumnWidths[column.key] || 'auto' }}
                >
                  {column.sortable ? (
                    <button
                      onClick={() => handleSort(column.key)}
                      className="flex items-center hover:text-slate-700"
                    >
                      {column.label}
                      {sortField === column.key && (
                        <svg
                          className={`w-4 h-4 ml-1 transform ${
                            sortDirection === 'desc' ? 'rotate-180' : ''
                          }`}
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                        >
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 15l7-7 7 7" />
                        </svg>
                      )}
                    </button>
                  ) : (
                    column.label
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="bg-theme-secondary divide-y divide-theme">
            {datasets.map((dataset, index) => (
              <tr
                key={dataset.id}
                className="hover:bg-theme-primary/30 transition-colors"
              >
                <td className="px-4 py-4">
                  <input
                    type="checkbox"
                    checked={selectedRows.has(dataset.id)}
                    onChange={() => toggleRowSelection(dataset.id)}
                    className="w-4 h-4 text-brand-accent-3 bg-theme-secondary border-theme rounded focus:ring-brand-accent-3 focus:ring-2"
                  />
                </td>
                {visibleColumnsArray.map(column => (
                  <td
                    key={column.key}
                    className="px-4 py-4"
                    style={{ width: calculateColumnWidths[column.key] || 'auto' }}
                  >
                    <div className={`${column.key === 'title' || column.key === 'data_source' ? 'break-words' : 'truncate'}`}
                         title={column.key === 'title' ? dataset.title : ''}>
                      {column.render(dataset)}
                    </div>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Empty state */}
      {datasets.length === 0 && (
        <div className="text-center py-12">
          <div className="text-4xl mb-4">📊</div>
          <h3 className="text-lg font-semibold text-theme-primary mb-2">No datasets found</h3>
          <p className="text-theme-secondary">Try adjusting your search or filters</p>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="px-6 py-4 border-t border-theme flex items-center justify-between">
          <div className="flex items-center space-x-2 text-sm text-theme-secondary">
            <span>Show</span>
            <select
              value={itemsPerPage}
              onChange={(e) => onItemsPerPageChange?.(Number(e.target.value))}
              className="bg-theme-secondary border border-theme rounded px-2 py-1 text-theme-primary focus:ring-brand-accent-3 focus:ring-2"
            >
              <option value={10}>10</option>
              <option value={20}>20</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
            <span>per page</span>
          </div>
          
          <div className="flex items-center space-x-2">
            <button
              onClick={() => onPageChange?.(currentPage - 1)}
              disabled={currentPage === 1}
              className="px-3 py-1.5 text-sm bg-theme-secondary border border-theme rounded text-theme-primary hover:bg-theme-primary/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              Previous
            </button>
            
            <span className="text-sm text-theme-secondary">
              Page {currentPage} of {totalPages}
            </span>
            
            <button
              onClick={() => onPageChange?.(currentPage + 1)}
              disabled={currentPage === totalPages}
              className="px-3 py-1.5 text-sm bg-theme-secondary border border-theme rounded text-theme-primary hover:bg-theme-primary/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

DataTable.propTypes = {
  datasets: PropTypes.array,
  onDatasetClick: PropTypes.func,
  loading: PropTypes.bool,
  currentPage: PropTypes.number,
  totalPages: PropTypes.number,
  itemsPerPage: PropTypes.number,
  onPageChange: PropTypes.func,
  onItemsPerPageChange: PropTypes.func,
  onSort: PropTypes.func,
  sortField: PropTypes.string,
  sortDirection: PropTypes.string,
  className: PropTypes.string
};

export default DataTable;