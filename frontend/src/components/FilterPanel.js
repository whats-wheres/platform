import React, { useState, useCallback, useEffect } from 'react';
import PropTypes from 'prop-types';
import apiClient from '../utils/api';
import TemporalSlider from './TemporalSlider';
import './FilterPanel.css';

const FilterPanel = ({
  facets = {},
  baseFacets = {},
  selectedFilters = {},
  onFilterChange,
  onClearFilters,
  loading = false,
  className = '',
  isMobile = false,
  isOpen = true,
  onToggle
}) => {

  // Debug logging for filter props
  useEffect(() => {
    console.log('DEBUG [FilterPanel]: Props received:', {
      facets,
      selectedFilters,
      facetsKeys: Object.keys(facets),
      selectedFiltersKeys: Object.keys(selectedFilters),
      facetsData: {
        data_types: facets.data_types?.length || 0,
        licensing: facets.licensing?.length || 0,
        data_sources: facets.data_sources?.length || 0,
        formats: facets.formats?.length || 0,
        access_methods: facets.access_methods?.length || 0
      }
    });
  }, [facets, selectedFilters]);
  
  const [expandedSections, setExpandedSections] = useState({
    data_type: true,
    licensing: true,
    source: true,
    format: true,
    access_method: true,
    quality: false,
    temporal: false,
    spatial: false,
    technical: false
  });

  const [osCategories, setOsCategories] = useState([]);
  const [osExpanded, setOsExpanded] = useState({});

  // Fetch OS product categories
  useEffect(() => {
    const fetchOsCategories = async () => {
      try {
        const response = await apiClient.get('/datasets/datasets/os_product_categories/');
        const data = response.data;
        if (data.categories) {
          setOsCategories(data.categories);
        }
      } catch (error) {
        console.error('Error fetching OS categories:', error);
      }
    };

    fetchOsCategories();
  }, []);

  const [qualityRange, setQualityRange] = useState([0, 100]);
  const [spatialFilters, setSpatialFilters] = useState({
    coverage_area: '',
    coordinate_system: ''
  });
  const [resolutionRange, setResolutionRange] = useState([0, 50]); // 0-50 meters
  const [scaleRange, setScaleRange] = useState([1000, 1000000]); // 1:1,000 to 1:1,000,000

  // Toggle section expansion
  const toggleSection = useCallback((section) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  }, []);

  // Handle quality score range
  const handleQualityChange = useCallback((min, max) => {
    setQualityRange([min, max]);
    onFilterChange?.('min_quality', min > 0 ? min : null);
    onFilterChange?.('max_quality', max < 100 ? max : null);
  }, [onFilterChange]);


  // Handle spatial filters
  const handleSpatialChange = useCallback((field, value) => {
    const newSpatial = { ...spatialFilters, [field]: value };
    setSpatialFilters(newSpatial);
    onFilterChange?.(field, value);
  }, [spatialFilters, onFilterChange]);

  // Handle resolution range
  const handleResolutionChange = useCallback((min, max) => {
    setResolutionRange([min, max]);
    onFilterChange?.('min_resolution', min > 0 ? min : null);
    onFilterChange?.('max_resolution', max < 50 ? max : null);
  }, [onFilterChange]);

  // Handle scale range for raster maps
  const handleScaleChange = useCallback((min, max) => {
    setScaleRange([min, max]);
    onFilterChange?.('min_scale', min > 1000 ? min : null);
    onFilterChange?.('max_scale', max < 1000000 ? max : null);
  }, [onFilterChange]);

  // Reset filters
  const handleClearAll = useCallback(() => {
    setQualityRange([0, 100]);
    setSpatialFilters({
      coverage_area: '',
      coordinate_system: ''
    });
    setResolutionRange([0, 50]);
    setScaleRange([1000, 1000000]);
    onClearFilters?.();
  }, [onClearFilters]);

  // Helper function to process facets with availability information
  const getMergedFilterOptions = (facetData, selectedValues, valueKey, displayKey = null) => {
    const facetMap = new Map();
    const selectedArray = Array.isArray(selectedValues) ? selectedValues : 
                         (selectedValues ? [selectedValues] : []);
    
    // Process facet data with availability info
    if (facetData && Array.isArray(facetData)) {
      facetData.forEach(item => {
        const key = item[valueKey] || item.item;
        const count = item.count || 0;
        const available = item.available !== false; // Default to true if not specified
        const isSelected = selectedArray.includes(key);
        
        facetMap.set(key, {
          ...item,
          [valueKey]: key,
          count: count,
          available: available || isSelected, // Selected items are always available
          isSelected: isSelected,
          displayKey: displayKey || valueKey
        });
      });
    }
    
    // Add selected values that might not be in facets
    selectedArray.forEach(value => {
      if (value && !facetMap.has(value)) {
        const item = {
          [valueKey]: value,
          item: value,
          count: 0,
          available: true, // Selected items are always available
          isSelected: true,
          fromSelected: true,
          displayKey: displayKey || valueKey
        };
        facetMap.set(value, item);
      }
    });
    
    return Array.from(facetMap.values()).sort((a, b) => {
      // Show selected items first, then available, then unavailable
      if (a.isSelected !== b.isSelected) return b.isSelected - a.isSelected;
      if (a.available !== b.available) return b.available - a.available;
      return b.count - a.count;
    });
  };

  const FilterSection = ({ title, sectionKey, children, count = null }) => (
    <div className="border-b border-slate-200 last:border-b-0">
      <button
        onClick={() => toggleSection(sectionKey)}
        className="w-full px-4 py-3 flex items-center justify-between hover:bg-slate-50 transition-colors"
      >
        <div className="flex items-center">
          <span className="text-sm font-medium text-slate-700">{title}</span>
          {count !== null && (
            <span className="ml-2 px-2 py-0.5 bg-slate-100 text-slate-600 text-xs rounded-full">
              {count}
            </span>
          )}
        </div>
        <svg
          className={`w-4 h-4 text-slate-500 transform transition-transform ${
            expandedSections[sectionKey] ? 'rotate-180' : ''
          }`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {expandedSections[sectionKey] && (
        <div className="px-4 pb-4">{children}</div>
      )}
    </div>
  );

  const activeFilterCount = Object.values(selectedFilters).filter(v => {
    if (Array.isArray(v)) {
      return v.length > 0;
    }
    return v && v !== '';
  }).length;

  return (
    <div className={`bg-white rounded-lg shadow-sm border border-slate-200 ${className}`}>
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-slate-900">Filters</h3>
          <div className="flex items-center space-x-2">
            {activeFilterCount > 0 && (
              <span className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded-full">
                {activeFilterCount} active
              </span>
            )}
            <button
              onClick={handleClearAll}
              className="text-sm text-blue-600 hover:text-blue-800"
            >
              Clear all
            </button>
          </div>
        </div>
      </div>

      {/* Filter Sections */}
      <div className="divide-y divide-slate-200">
        {/* Data Type */}
        <FilterSection 
          title="Data Type" 
          sectionKey="data_type"
          count={facets.data_types?.length}
        >
          <div className="space-y-2">
            {getMergedFilterOptions(facets.data_types, selectedFilters.data_type, 'data_type').map(item => (
              <label 
                key={item.data_type} 
                className={`flex items-center ${
                  item.available ? 'cursor-pointer' : 'cursor-pointer opacity-60'
                } hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors`}
              >
                <input
                  type="radio"
                  name="data_type"
                  value={item.data_type}
                  checked={selectedFilters.data_type === item.data_type}
                  onChange={(e) => onFilterChange?.('data_type', e.target.value)}
                  className="w-4 h-4 text-blue-600 border-slate-300 focus:ring-blue-500"
                />
                <div className="ml-2 flex items-center flex-1">
                  <div className={`w-3 h-3 rounded-full mr-2 ${
                    item.data_type === 'vector' ? 'bg-green-400' :
                    item.data_type === 'raster' ? 'bg-red-400' :
                    item.data_type === 'timeseries' ? 'bg-amber-400' :
                    item.data_type === '3d' ? 'bg-violet-400' : 'bg-blue-400'
                  }`}></div>
                  <span className={`text-sm capitalize ${
                    selectedFilters.data_type === item.data_type ? 'text-blue-600 font-semibold' :
                    item.available ? 'text-slate-700' : 'text-slate-400'
                  }`}>
                    {item.data_type}
                  </span>
                </div>
                <span className={`text-xs ${
                  selectedFilters.data_type === item.data_type ? 'text-blue-600 font-semibold' :
                  item.available ? 'text-slate-500' : 'text-slate-400'
                }`}>
                  ({item.count})
                </span>
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Licensing */}
        <FilterSection 
          title="License Type" 
          sectionKey="licensing"
          count={facets.licensing?.length}
        >
          <div className="space-y-2">
            {getMergedFilterOptions(facets.licensing, selectedFilters.licensing, 'licensing').map(item => (
              <label 
                key={item.licensing} 
                className={`flex items-center ${
                  item.available ? 'cursor-pointer' : 'cursor-pointer opacity-60'
                } hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors`}
              >
                <input
                  type="checkbox"
                  value={item.licensing}
                  checked={item.isSelected}
                  onChange={(e) => {
                    onFilterChange?.('licensing', e.target.checked ? e.target.value : '');
                  }}
                  className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                />
                <span className={`ml-2 text-sm capitalize ${
                  item.isSelected ? 'text-blue-600 font-semibold' : 
                  item.available ? 'text-slate-700' : 'text-slate-400'
                }`}>
                  {item.licensing}
                </span>
                <span className={`ml-auto text-xs ${
                  item.isSelected ? 'text-blue-600 font-semibold' : 
                  item.available ? 'text-slate-500' : 'text-slate-400'
                }`}>
                  ({item.count})
                </span>
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Data Source */}
        <FilterSection 
          title="Data Source" 
          sectionKey="source"
          count={facets.data_sources?.length}
        >
          <div className="space-y-2">
            {getMergedFilterOptions(facets.data_sources, selectedFilters.source, 'data_source__name').slice(0, 12).map((item, index) => {
              const isOrdnanceSurvey = item.data_source__name === 'Ordnance Survey';
              
              return (
                <div key={item.data_source__name || index}>
                  {/* Main data source checkbox */}
                  <label className={`flex items-center ${
                    item.available ? 'cursor-pointer' : 'cursor-pointer opacity-60'
                  } hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors`}>
                    <input
                      type="checkbox"
                      value={item.data_source__name}
                      checked={item.isSelected}
                      onChange={(e) => {
                        onFilterChange?.('source', e.target.checked ? e.target.value : '');
                      }}
                      className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                    />
                    <span className={`ml-2 text-sm truncate flex-1 ${
                      item.isSelected ? 'text-blue-600 font-semibold' : 
                      item.available ? 'text-slate-700' : 'text-slate-400'
                    }`}>
                      {item.data_source__name}
                    </span>
                    
                    {/* Expand/collapse button for OS */}
                    {isOrdnanceSurvey && osCategories.length > 0 && (
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          setOsExpanded(prev => ({ ...prev, os: !prev.os }));
                        }}
                        className="ml-1 p-1 rounded hover:bg-slate-200"
                      >
                        <svg className={`w-3 h-3 transition-transform ${osExpanded.os ? 'rotate-90' : ''}`} 
                             fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M7.293 14.707a1 1 0 010-1.414L10.586 10 7.293 6.707a1 1 0 011.414-1.414l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414 0z" clipRule="evenodd" />
                        </svg>
                      </button>
                    )}
                    
                    <span className={`ml-2 text-xs ${
                      item.isSelected ? 'text-blue-600 font-semibold' : 
                      item.available ? 'text-slate-500' : 'text-slate-400'
                    }`}>
                      ({item.count})
                    </span>
                  </label>

                  {/* OS Product Categories (hierarchical) */}
                  {isOrdnanceSurvey && osExpanded.os && osCategories.length > 0 && (
                    <div className="ml-6 mt-2 space-y-1 border-l-2 border-slate-200 pl-3">
                      {osCategories.map(category => (
                        <label 
                          key={category.key} 
                          className="flex items-center cursor-pointer hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors"
                        >
                          <input
                            type="checkbox"
                            value={category.key}
                            checked={selectedFilters.os_product_category?.includes(category.key) || false}
                            onChange={(e) => {
                              onFilterChange?.('os_product_category', e.target.checked ? e.target.value : '');
                            }}
                            className="w-3 h-3 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                          />
                          <span className="ml-2 text-xs text-slate-600 truncate flex-1">
                            {category.name}
                          </span>
                          <span className="ml-1 text-xs text-slate-400">
                            ({category.count})
                          </span>
                        </label>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
            
            {facets.data_sources?.length > 10 && (
              <button className="text-xs text-blue-600 hover:text-blue-800 mt-1">
                Show {facets.data_sources.length - 10} more...
              </button>
            )}
          </div>
        </FilterSection>

        {/* File Format */}
        <FilterSection 
          title="File Format" 
          sectionKey="format"
          count={facets.formats?.length}
        >
          <div className="space-y-2">
            {getMergedFilterOptions(facets.formats, selectedFilters.format, 'item').slice(0, 10).map((item, index) => (
              <label 
                key={item.item || index} 
                className={`flex items-center ${
                  item.available ? 'cursor-pointer' : 'cursor-pointer opacity-60'
                } hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors`}
              >
                <input
                  type="checkbox"
                  value={item.item}
                  checked={item.isSelected}
                  onChange={(e) => {
                    onFilterChange?.('format', e.target.checked ? e.target.value : '');
                  }}
                  className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                />
                <span className={`ml-2 text-sm uppercase ${
                  item.isSelected ? 'text-blue-600 font-semibold' : 
                  item.available ? 'text-slate-700' : 'text-slate-400'
                }`}>
                  {item.item}
                </span>
                <span className={`ml-auto text-xs ${
                  item.isSelected ? 'text-blue-600 font-semibold' : 
                  item.available ? 'text-slate-500' : 'text-slate-400'
                }`}>
                  ({item.count})
                </span>
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Access Method */}
        <FilterSection
          title="Access Method"
          sectionKey="access_method"
          count={facets.access_methods?.length}
        >
          <div className="space-y-2">
            {getMergedFilterOptions(facets.access_methods, selectedFilters.access_method, 'method').slice(0, 10).map((item, index) => (
              <label
                key={item.method || index}
                className={`flex items-center ${
                  item.available ? 'cursor-pointer' : 'cursor-pointer opacity-60'
                } hover:bg-slate-50 px-2 py-1 -mx-2 rounded transition-colors`}
              >
                <input
                  type="checkbox"
                  value={item.method}
                  checked={item.isSelected}
                  onChange={(e) => {
                    onFilterChange?.('access_method', e.target.checked ? e.target.value : '');
                  }}
                  className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                />
                <span className={`ml-2 text-sm uppercase ${
                  item.isSelected ? 'text-blue-600 font-semibold' :
                  item.available ? 'text-slate-700' : 'text-slate-400'
                }`}>
                  {item.method}
                </span>
                <span className={`ml-auto text-xs ${
                  item.isSelected ? 'text-blue-600 font-semibold' :
                  item.available ? 'text-slate-500' : 'text-slate-400'
                }`}>
                  ({item.count})
                </span>
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Quality Score */}
        <FilterSection title="Quality Score" sectionKey="quality">
          <div className="space-y-4">
            <div className="flex items-center space-x-4">
              <div className="flex-1">
                <label className="block text-xs text-slate-600 mb-1">Min Score</label>
                <div className="space-y-2">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    step="1"
                    value={qualityRange[0]}
                    onChange={(e) => handleQualityChange(Number(e.target.value), qualityRange[1])}
                    className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer slider"
                  />
                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={qualityRange[0]}
                    onChange={(e) => {
                      const val = Math.min(Math.max(0, Number(e.target.value)), qualityRange[1]);
                      handleQualityChange(val, qualityRange[1]);
                    }}
                    className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
              </div>
              <div className="flex-1">
                <label className="block text-xs text-slate-600 mb-1">Max Score</label>
                <div className="space-y-2">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    step="1"
                    value={qualityRange[1]}
                    onChange={(e) => handleQualityChange(qualityRange[0], Number(e.target.value))}
                    className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer slider"
                  />
                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={qualityRange[1]}
                    onChange={(e) => {
                      const val = Math.min(Math.max(qualityRange[0], Number(e.target.value)), 100);
                      handleQualityChange(qualityRange[0], val);
                    }}
                    className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
              </div>
            </div>
            <div className="flex space-x-2">
              {[
                { label: 'High (80+)', min: 80, max: 100 },
                { label: 'Medium (60+)', min: 60, max: 100 },
                { label: 'Any (0+)', min: 0, max: 100 }
              ].map(preset => (
                <button
                  key={preset.label}
                  onClick={() => handleQualityChange(preset.min, preset.max)}
                  className="px-2 py-1 text-xs border border-slate-300 dark:border-slate-600 stealth:border-slate-700 rounded hover:bg-slate-50 dark:hover:bg-slate-700 stealth:hover:bg-slate-800 text-slate-700 dark:text-slate-300 stealth:text-slate-300 dark:bg-slate-800 stealth:bg-slate-900"
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>
        </FilterSection>

        {/* Temporal Coverage */}
        <FilterSection title="Time Period" sectionKey="temporal">
          <TemporalSlider
            startYear={1950}
            endYear={new Date().getFullYear()}
            defaultStartYear={selectedFilters.temporal_start ? parseInt(selectedFilters.temporal_start) : 1950}
            defaultEndYear={selectedFilters.temporal_end ? parseInt(selectedFilters.temporal_end) : new Date().getFullYear()}
            onChange={(values) => {
              onFilterChange?.('temporal_start', values.temporal_start?.toString());
              onFilterChange?.('temporal_end', values.temporal_end?.toString());
            }}
            className="temporal-filter-section"
            disabled={loading}
          />
        </FilterSection>

        {/* Spatial Characteristics */}
        <FilterSection title="Spatial Properties" sectionKey="spatial">
          <div className="space-y-3">
            <div>
              <label className="block text-xs text-slate-600 mb-1">Coverage Area</label>
              <select
                value={spatialFilters.coverage_area}
                onChange={(e) => handleSpatialChange('coverage_area', e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded text-sm focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">Any coverage</option>
                <option value="national">National (UK-wide)</option>
                <option value="regional">Regional</option>
                <option value="local">Local/City</option>
                <option value="site_specific">Site-specific</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-600 mb-2">Resolution (meters)</label>
              <div className="space-y-4">
                <div className="flex items-center space-x-4">
                  <div className="flex-1">
                    <label className="block text-xs text-slate-600 mb-1">Min (m)</label>
                    <div className="space-y-2">
                      <input
                        type="range"
                        min="0"
                        max="50"
                        step="1"
                        value={resolutionRange[0]}
                        onChange={(e) => handleResolutionChange(Number(e.target.value), resolutionRange[1])}
                        className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer slider"
                      />
                      <input
                        type="number"
                        min="0"
                        max="50"
                        value={resolutionRange[0]}
                        onChange={(e) => {
                          const val = Math.min(Math.max(0, Number(e.target.value)), resolutionRange[1]);
                          handleResolutionChange(val, resolutionRange[1]);
                        }}
                        className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                      />
                    </div>
                  </div>
                  <div className="flex-1">
                    <label className="block text-xs text-slate-600 mb-1">Max (m)</label>
                    <div className="space-y-2">
                      <input
                        type="range"
                        min="0"
                        max="50"
                        step="1"
                        value={resolutionRange[1]}
                        onChange={(e) => handleResolutionChange(resolutionRange[0], Number(e.target.value))}
                        className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer slider"
                      />
                      <input
                        type="number"
                        min="0"
                        max="50"
                        value={resolutionRange[1]}
                        onChange={(e) => {
                          const val = Math.min(Math.max(resolutionRange[0], Number(e.target.value)), 50);
                          handleResolutionChange(resolutionRange[0], val);
                        }}
                        className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                      />
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {[
                    { label: 'High (<5m)', min: 0, max: 5 },
                    { label: 'Medium (5-15m)', min: 5, max: 15 },
                    { label: 'Coarse (15-50m)', min: 15, max: 50 },
                    { label: 'Any', min: 0, max: 50 }
                  ].map(preset => (
                    <button
                      key={preset.label}
                      onClick={() => handleResolutionChange(preset.min, preset.max)}
                      className="px-2 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
            
            {/* Scale Filter for Raster Maps */}
            <div>
              <label className="block text-xs text-slate-600 mb-2">Map Scale (for Raster)</label>
              <div className="space-y-4">
                <div className="flex items-center space-x-4">
                  <div className="flex-1">
                    <label className="block text-xs text-slate-600 mb-1">Min Scale</label>
                    <select
                      value={scaleRange[0]}
                      onChange={(e) => handleScaleChange(Number(e.target.value), scaleRange[1])}
                      className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                    >
                      <option value="1000">1:1,000</option>
                      <option value="2500">1:2,500</option>
                      <option value="5000">1:5,000</option>
                      <option value="10000">1:10,000</option>
                      <option value="25000">1:25,000</option>
                      <option value="50000">1:50,000</option>
                      <option value="100000">1:100,000</option>
                      <option value="250000">1:250,000</option>
                      <option value="500000">1:500,000</option>
                      <option value="1000000">1:1,000,000</option>
                    </select>
                  </div>
                  <div className="flex-1">
                    <label className="block text-xs text-slate-600 mb-1">Max Scale</label>
                    <select
                      value={scaleRange[1]}
                      onChange={(e) => handleScaleChange(scaleRange[0], Number(e.target.value))}
                      className="w-full px-2 py-1 text-xs border border-slate-300 rounded focus:ring-blue-500 focus:border-blue-500"
                    >
                      <option value="1000">1:1,000</option>
                      <option value="2500">1:2,500</option>
                      <option value="5000">1:5,000</option>
                      <option value="10000">1:10,000</option>
                      <option value="25000">1:25,000</option>
                      <option value="50000">1:50,000</option>
                      <option value="100000">1:100,000</option>
                      <option value="250000">1:250,000</option>
                      <option value="500000">1:500,000</option>
                      <option value="1000000">1:1,000,000</option>
                    </select>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {[
                    { label: 'Large Scale (1:10k)', min: 1000, max: 10000 },
                    { label: 'Medium Scale (1:50k)', min: 10000, max: 50000 },
                    { label: 'Small Scale (1:250k+)', min: 250000, max: 1000000 },
                    { label: 'Any Scale', min: 1000, max: 1000000 }
                  ].map(preset => (
                    <button
                      key={preset.label}
                      onClick={() => handleScaleChange(preset.min, preset.max)}
                      className="px-2 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
            
            <div>
              <label className="block text-xs text-slate-600 mb-1">Coordinate System</label>
              <select
                value={spatialFilters.coordinate_system}
                onChange={(e) => handleSpatialChange('coordinate_system', e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded text-sm focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">Any projection</option>
                <option value="wgs84">WGS84 (EPSG:4326)</option>
                <option value="osgb36">OSGB36 (EPSG:27700)</option>
                <option value="web_mercator">Web Mercator (EPSG:3857)</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
        </FilterSection>

        {/* Technical Specifications */}
        <FilterSection title="Technical Details" sectionKey="technical">
          <div className="space-y-3">
            <div>
              <label className="block text-xs text-slate-600 mb-2">Access Methods</label>
              <div className="space-y-2">
                {[
                  { key: 'has_api', label: 'API Available' },
                  { key: 'has_download', label: 'Direct Download' },
                  { key: 'has_wms', label: 'WMS Service' },
                  { key: 'has_wfs', label: 'WFS Service' }
                ].map(method => (
                  <label key={method.key} className="flex items-center">
                    <input
                      type="checkbox"
                      checked={selectedFilters[method.key] || false}
                      onChange={(e) => onFilterChange?.(method.key, e.target.checked)}
                      className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                    />
                    <span className="ml-2 text-sm text-slate-600">{method.label}</span>
                  </label>
                ))}
              </div>
            </div>
            
            <div>
              <label className="block text-xs text-slate-600 mb-2">Data Standards</label>
              <div className="space-y-2">
                {[
                  { key: 'iso_compliant', label: 'ISO Compliant' },
                  { key: 'inspire_compliant', label: 'INSPIRE Compliant' },
                  { key: 'open_standards', label: 'Open Standards Only' }
                ].map(standard => (
                  <label key={standard.key} className="flex items-center">
                    <input
                      type="checkbox"
                      checked={selectedFilters[standard.key] || false}
                      onChange={(e) => onFilterChange?.(standard.key, e.target.checked)}
                      className="w-4 h-4 text-blue-600 border-slate-300 rounded focus:ring-blue-500"
                    />
                    <span className="ml-2 text-sm text-slate-600">{standard.label}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>
        </FilterSection>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="absolute inset-0 bg-white/75 flex items-center justify-center">
          <div className="flex items-center text-sm text-slate-600">
            <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mr-2"></div>
            Updating filters...
          </div>
        </div>
      )}
    </div>
  );
};

FilterPanel.propTypes = {
  facets: PropTypes.object,
  selectedFilters: PropTypes.object,
  onFilterChange: PropTypes.func,
  onClearFilters: PropTypes.func,
  loading: PropTypes.bool,
  className: PropTypes.string
};

export default FilterPanel;
