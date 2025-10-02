import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from 'react-query';
import apiClient from '../utils/api';
import {
  Squares2X2Icon,
  MagnifyingGlassIcon,
  GlobeEuropeAfricaIcon,
  MapIcon,
  ChartBarIcon,
  DocumentTextIcon,
  CloudArrowDownIcon,
  ServerIcon,
  PhotoIcon,
  BuildingOfficeIcon,
  HomeIcon,
  WifiIcon,
  CogIcon,
  BeakerIcon,
  AcademicCapIcon,
  TruckIcon,
  ScaleIcon,
  CubeIcon,
  GlobeAltIcon,
  ShieldCheckIcon,
  BanknotesIcon,
  UserGroupIcon,
  ArchiveBoxIcon,
  LockClosedIcon,
  LockOpenIcon,
  ClockIcon,
  CalendarIcon,
  DocumentDuplicateIcon,
  StarIcon,
  ChartPieIcon
} from '@heroicons/react/24/outline';

const CategoryBrowsing = ({ 
  className = "", 
  showTitle = true,
  limit = 8, // Show fewer categories on homepage for better focus
  variant = "homepage" // "homepage" or "explore"
}) => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('types');
  const [isExpanded, setIsExpanded] = useState(false);
  
  // Fetch statistics for category breakdown
  const { data: statsData, isLoading: statsLoading } = useQuery(
    'categoryStatistics',
    () => apiClient.get('/datasets/datasets/statistics/').then(res => res.data),
    { staleTime: 300000 }
  );

  // Data type icons for visual consistency
  const categoryIcons = {
    vector: { icon: GlobeEuropeAfricaIcon, color: 'var(--brand-accent-3)' },
    raster: { icon: PhotoIcon, color: 'var(--brand-accent-1)' },
    timeseries: { icon: ChartBarIcon, color: 'var(--brand-accent-2)' },
    tabular: { icon: DocumentTextIcon, color: 'var(--brand-accent-1)' },
    elevation: { icon: MapIcon, color: 'var(--brand-accent-3)' }
  };

  // ISO 19115 Topic Category Icons
  const topicCategoryIcons = {
    boundaries: { icon: ShieldCheckIcon, color: 'var(--brand-accent-2)' },
    elevation: { icon: MapIcon, color: 'var(--brand-accent-3)' },
    transportation: { icon: TruckIcon, color: 'var(--brand-accent-1)' },
    environment: { icon: CubeIcon, color: 'var(--brand-accent-3)' },
    imageryBaseMapsEarthCover: { icon: PhotoIcon, color: 'var(--brand-accent-1)' },
    geoscientificInformation: { icon: BeakerIcon, color: 'var(--brand-accent-2)' },
    inlandWaters: { icon: GlobeAltIcon, color: 'var(--brand-accent-2)' },
    location: { icon: MapIcon, color: 'var(--brand-accent-1)' },
    planningCadastre: { icon: BuildingOfficeIcon, color: 'var(--brand-accent-2)' },
    society: { icon: UserGroupIcon, color: 'var(--brand-accent-3)' },
    structure: { icon: HomeIcon, color: 'var(--brand-accent-2)' },
    economy: { icon: BanknotesIcon, color: 'var(--brand-accent-3)' },
    farming: { icon: ScaleIcon, color: 'var(--brand-accent-1)' }
  };

  // Access Method Icons
  const accessMethodIcons = {
    download: { icon: CloudArrowDownIcon, color: 'var(--brand-accent-3)' },
    api: { icon: ServerIcon, color: 'var(--brand-accent-2)' },
    wms: { icon: MapIcon, color: 'var(--brand-accent-1)' },
    wfs: { icon: CogIcon, color: 'var(--brand-accent-2)' },
    wmts: { icon: Squares2X2Icon, color: 'var(--brand-accent-1)' },
    wcs: { icon: PhotoIcon, color: 'var(--brand-accent-2)' },
    ogcapi: { icon: WifiIcon, color: 'var(--brand-accent-3)' }
  };

  // Geographic Coverage Icons
  const coverageIcons = {
    global: { icon: GlobeEuropeAfricaIcon, color: 'var(--brand-accent-2)' },
    national: { icon: ShieldCheckIcon, color: 'var(--brand-accent-3)' },
    regional: { icon: MapIcon, color: 'var(--brand-accent-1)' },
    local: { icon: HomeIcon, color: 'var(--brand-accent-2)' }
  };

  // Resolution Category Icons
  const resolutionIcons = {
    high_res: { icon: MagnifyingGlassIcon, color: 'var(--brand-accent-3)' },
    medium_res: { icon: PhotoIcon, color: 'var(--brand-accent-1)' },
    low_res: { icon: Squares2X2Icon, color: 'var(--brand-accent-2)' }
  };

  // Licensing Category Icons
  const licensingIcons = {
    open: { icon: LockOpenIcon, color: 'var(--brand-accent-2)' },
    commercial: { icon: BanknotesIcon, color: 'var(--brand-accent-3)' },
    restricted: { icon: LockClosedIcon, color: 'var(--brand-accent-1)' },
    unknown: { icon: ShieldCheckIcon, color: 'var(--brand-fg-subtle)' }
  };

  // Update Frequency Icons
  const frequencyIcons = {
    'real-time': { icon: ClockIcon, color: 'var(--brand-accent-3)' },
    continuous: { icon: ClockIcon, color: 'var(--brand-accent-3)' },
    daily: { icon: CalendarIcon, color: 'var(--brand-accent-2)' },
    weekly: { icon: CalendarIcon, color: 'var(--brand-accent-1)' },
    monthly: { icon: CalendarIcon, color: 'var(--brand-accent-2)' },
    quarterly: { icon: ArchiveBoxIcon, color: 'var(--brand-accent-1)' },
    annually: { icon: ArchiveBoxIcon, color: 'var(--brand-accent-2)' },
    irregular: { icon: ChartPieIcon, color: 'var(--brand-fg-subtle)' },
    static: { icon: DocumentDuplicateIcon, color: 'var(--brand-accent-1)' }
  };

  // Data Source Icons (generic mapping)
  const sourceIcons = {
    default: { icon: ServerIcon, color: 'var(--brand-accent-2)' }
  };

  // File Format Icons (common formats)
  const formatIcons = {
    shapefile: { icon: MapIcon, color: 'var(--brand-accent-3)' },
    geojson: { icon: CogIcon, color: 'var(--brand-accent-2)' },
    geotiff: { icon: PhotoIcon, color: 'var(--brand-accent-1)' },
    csv: { icon: DocumentTextIcon, color: 'var(--brand-accent-2)' },
    kml: { icon: GlobeAltIcon, color: 'var(--brand-accent-1)' },
    gml: { icon: CogIcon, color: 'var(--brand-accent-3)' },
    default: { icon: DocumentDuplicateIcon, color: 'var(--brand-accent-2)' }
  };

  // Quality Score Icons
  const qualityIcons = {
    high_quality: { icon: StarIcon, color: 'var(--brand-accent-3)' },
    medium_quality: { icon: StarIcon, color: 'var(--brand-accent-2)' },
    basic_quality: { icon: StarIcon, color: 'var(--brand-accent-1)' },
    unrated: { icon: ChartPieIcon, color: 'var(--brand-fg-subtle)' }
  };

  // Tab Configuration - simplified for homepage unless expanded
  const allTabs = [
    { id: 'types', label: 'By Type', icon: Squares2X2Icon, tooltip: 'Browse by data format type' },
    { id: 'topics', label: 'By Topic', icon: AcademicCapIcon, tooltip: 'Browse by ISO 19115 topic categories' },
    { id: 'access', label: 'By Access', icon: ServerIcon, tooltip: 'Browse by data access method' }
  ];
  
  const categoryTabs = (variant === "homepage" && !isExpanded) 
    ? allTabs
    : [
        ...allTabs,
        { id: 'coverage', label: 'By Coverage', icon: GlobeEuropeAfricaIcon, tooltip: 'Browse by geographic coverage area' },
        { id: 'precision', label: 'By Precision', icon: MagnifyingGlassIcon, tooltip: 'Browse by data resolution/precision' },
        { id: 'licensing', label: 'By Licence', icon: LockOpenIcon, tooltip: 'Browse by data licensing terms' },
        { id: 'frequency', label: 'By Update', icon: ClockIcon, tooltip: 'Browse by update frequency' },
        { id: 'formats', label: 'By Format', icon: DocumentDuplicateIcon, tooltip: 'Browse by file format' },
        { id: 'sources', label: 'By Source', icon: ServerIcon, tooltip: 'Browse by data provider' },
        { id: 'quality', label: 'By Quality', icon: StarIcon, tooltip: 'Browse by quality rating' }
      ];

  const handleCategoryClick = (category, type = 'data_type') => {
    const params = { [type]: category };
    const queryString = new URLSearchParams(params).toString();
    navigate(`/explore?${queryString}`);
  };

  const handleTopicCategoryClick = (category) => {
    handleCategoryClick(category, 'topic_categories');
  };

  const handleAccessMethodClick = (method) => {
    handleCategoryClick(method, 'access_methods');
  };

  const formatNumber = (num) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num?.toString() || '0';
  };

  const renderDataTypes = () => {
    if (!statsData?.data_types || Object.keys(statsData.data_types).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.data_types)
      .sort(([a], [b]) => a.localeCompare(b));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([category, count]) => {
          const categoryInfo = categoryIcons[category] || { 
            icon: GlobeEuropeAfricaIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={category}
              onClick={() => handleCategoryClick(category)}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <categoryInfo.icon className="w-6 h-6" style={{ color: categoryInfo.color }} />
                </div>
                <div>
                  <h3 className="text-lg font-semibold capitalize group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {category.charAt(0).toUpperCase() + category.slice(1)} Data
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-2)' }}>
                  {formatNumber(count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderTopicCategories = () => {
    if (!statsData?.topic_categories || Object.keys(statsData.topic_categories).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.topic_categories)
      .sort(([, a], [, b]) => a.name.localeCompare(b.name));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([category, data]) => {
          const categoryInfo = topicCategoryIcons[category] || { 
            icon: AcademicCapIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={category}
              onClick={() => handleTopicCategoryClick(category)}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <categoryInfo.icon className="w-6 h-6" style={{ color: categoryInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderAccessMethods = () => {
    if (!statsData?.access_methods || Object.keys(statsData.access_methods).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.access_methods)
      .sort(([, a], [, b]) => a.name.localeCompare(b.name));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([method, data]) => {
          const methodInfo = accessMethodIcons[method] || { 
            icon: ServerIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={method}
              onClick={() => handleAccessMethodClick(method)}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <methodInfo.icon className="w-6 h-6" style={{ color: methodInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-1)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderCoverage = () => {
    if (!statsData?.geographic_coverage) {
      return renderEmptyState();
    }

    const coverageLabels = {
      global: 'Global Coverage',
      national: 'National (UK)',
      regional: 'Regional',
      local: 'Local/High-Res'
    };

    const entries = Object.entries(statsData.geographic_coverage)
      .filter(([_, count]) => count > 0)
      .sort(([a], [b]) => coverageLabels[a].localeCompare(coverageLabels[b]));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([coverage, count]) => {
          const coverageInfo = coverageIcons[coverage] || { 
            icon: MapIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={coverage}
              onClick={() => handleCategoryClick(coverage, 'coverage')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <coverageInfo.icon className="w-6 h-6" style={{ color: coverageInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {coverageLabels[coverage]}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-1)' }}>
                  {formatNumber(count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderResolution = () => {
    if (!statsData?.resolution_categories) {
      return renderEmptyState();
    }

    const resolutionLabels = {
      high_res: 'High Resolution (<1m)',
      medium_res: 'Medium Resolution (1-10m)', 
      low_res: 'Low Resolution (>10m)'
    };

    const entries = Object.entries(statsData.resolution_categories)
      .filter(([_, count]) => count > 0)
      .sort(([a], [b]) => resolutionLabels[a].localeCompare(resolutionLabels[b]));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([resolution, count]) => {
          const resolutionInfo = resolutionIcons[resolution] || { 
            icon: PhotoIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={resolution}
              onClick={() => handleCategoryClick(resolution, 'resolution')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <resolutionInfo.icon className="w-6 h-6" style={{ color: resolutionInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {resolutionLabels[resolution]}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                  {formatNumber(count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderLicensing = () => {
    if (!statsData?.licensing_categories || Object.keys(statsData.licensing_categories).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.licensing_categories)
      .sort(([, a], [, b]) => a.name.localeCompare(b.name));
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([license, data]) => {
          const licenseInfo = licensingIcons[license] || { 
            icon: ShieldCheckIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={license}
              onClick={() => handleCategoryClick(license, 'licensing')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <licenseInfo.icon className="w-6 h-6" style={{ color: licenseInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-2)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderUpdateFrequency = () => {
    if (!statsData?.update_frequency_categories || Object.keys(statsData.update_frequency_categories).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.update_frequency_categories)
      .sort(([, a], [, b]) => b.count - a.count); // Sort by count descending
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([frequency, data]) => {
          const frequencyInfo = frequencyIcons[frequency] || { 
            icon: ClockIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={frequency}
              onClick={() => handleCategoryClick(frequency, 'update_frequency')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <frequencyInfo.icon className="w-6 h-6" style={{ color: frequencyInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-1)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderFileFormats = () => {
    if (!statsData?.file_formats || Object.keys(statsData.file_formats).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.file_formats)
      .sort(([, a], [, b]) => b.count - a.count); // Sort by count descending
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([format, data]) => {
          const formatInfo = formatIcons[format] || formatIcons.default;
          
          return (
            <button
              key={format}
              onClick={() => handleCategoryClick(format, 'formats_available')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <formatInfo.icon className="w-6 h-6" style={{ color: formatInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderDataSources = () => {
    if (!statsData?.data_sources || Object.keys(statsData.data_sources).length === 0) {
      return renderEmptyState();
    }

    const entries = Object.entries(statsData.data_sources)
      .sort(([, a], [, b]) => b.count - a.count); // Sort by count descending
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([source, data]) => {
          const sourceInfo = sourceIcons.default;
          
          return (
            <button
              key={source}
              onClick={() => handleCategoryClick(data.name, 'data_source')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <sourceInfo.icon className="w-6 h-6" style={{ color: sourceInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {data.name}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-2)' }}>
                  {formatNumber(data.count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderQuality = () => {
    if (!statsData?.quality_categories) {
      return renderEmptyState();
    }

    const qualityLabels = {
      high_quality: 'High Quality (80%+)',
      medium_quality: 'Medium Quality (50-79%)',
      basic_quality: 'Basic Quality (<50%)',
      unrated: 'Unrated'
    };

    const entries = Object.entries(statsData.quality_categories)
      .filter(([_, count]) => count > 0)
      .sort(([a], [b]) => {
        const order = ['high_quality', 'medium_quality', 'basic_quality', 'unrated'];
        return order.indexOf(a) - order.indexOf(b);
      });
    
    // Limit for homepage variant unless expanded
    const shouldLimit = variant === "homepage" && !isExpanded;
    const displayEntries = shouldLimit ? entries.slice(0, limit) : entries;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {displayEntries.map(([quality, count]) => {
          const qualityInfo = qualityIcons[quality] || { 
            icon: StarIcon, 
            color: 'var(--brand-accent-2)' 
          };
          
          return (
            <button
              key={quality}
              onClick={() => handleCategoryClick(quality, 'quality_score')}
              className="rounded-lg border p-6 hover:shadow-lg transition-all text-left group hover:border-green-400"
              style={{ 
                background: 'rgba(255, 255, 255, 0.05)', 
                backdropFilter: 'blur(10px)',
                borderColor: 'rgba(232, 232, 232, 0.1)',
                boxShadow: '0 1px 3px rgba(184, 138, 244, 0.1)'
              }}
            >
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg flex items-center justify-center mr-4" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
                  <qualityInfo.icon className="w-6 h-6" style={{ color: qualityInfo.color }} />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold group-hover:text-gradient-brand transition-colors" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
                    {qualityLabels[quality]}
                  </h3>
                </div>
              </div>
              
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold" style={{ color: 'var(--brand-accent-3)' }}>
                  {formatNumber(count)}
                </span>
                <span className="text-sm group-hover:text-gradient-brand transition-colors" style={{ color: 'var(--brand-fg-subtle)' }}>
                  Datasets →
                </span>
              </div>
            </button>
          );
        })}
      </div>
    );
  };

  const renderCategoryGrid = () => {
    if (statsLoading) {
      return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[...Array(limit)].map((_, i) => (
            <div key={i} className="rounded-lg p-6 animate-pulse backdrop-blur-sm" style={{ background: 'rgba(255, 255, 255, 0.05)' }}>
              <div className="flex items-center mb-4">
                <div className="w-12 h-12 rounded-lg mr-4" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                <div className="h-4 rounded flex-1" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
              </div>
              <div className="h-6 rounded mb-2" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
              <div className="h-3 rounded w-2/3" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
            </div>
          ))}
        </div>
      );
    }

    switch (activeTab) {
      case 'types':
        return renderDataTypes();
      case 'topics':
        return renderTopicCategories();
      case 'access':
        return renderAccessMethods();
      case 'coverage':
        return renderCoverage();
      case 'precision':
        return renderResolution();
      case 'licensing':
        return renderLicensing();
      case 'frequency':
        return renderUpdateFrequency();
      case 'formats':
        return renderFileFormats();
      case 'sources':
        return renderDataSources();
      case 'quality':
        return renderQuality();
      default:
        return renderDataTypes();
    }
  };

  const renderEmptyState = () => (
    <div className="text-center py-8">
      <Squares2X2Icon className="w-12 h-12 mx-auto mb-4" style={{ color: 'var(--brand-fg-subtle)' }} />
      <p style={{ color: 'var(--brand-fg-subtle)' }}>Categories loading...</p>
    </div>
  );

  return (
    <div className={`category-browsing-section ${className}`}>
      {showTitle && (
        <div className="flex items-center mb-6">
          <Squares2X2Icon className="w-6 h-6 mr-3" style={{ color: 'var(--brand-accent-3)' }} />
          <h2 className="text-2xl font-semibold" style={{ fontFamily: 'Raleway, sans-serif', color: 'var(--brand-fg)' }}>
            Browse by <span className="text-gradient-brand">Category</span>
          </h2>
        </div>
      )}

      {/* Category Tabs */}
      <div className="mb-6">
        <nav className="flex space-x-1 rounded-lg p-1" style={{ background: 'rgba(232, 232, 232, 0.05)' }}>
          {categoryTabs.map(({ id, label, icon: TabIcon, tooltip }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              title={tooltip}
              className={`flex items-center px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                activeTab === id ? 'shadow-sm' : ''
              }`}
              style={{
                background: activeTab === id ? 'var(--brand-bg-elevated)' : 'transparent',
                color: activeTab === id ? 'var(--brand-accent-3)' : 'var(--brand-fg-subtle)',
                fontFamily: 'Open Sans, sans-serif'
              }}
            >
              <TabIcon className="w-4 h-4 mr-2" />
              {label}
            </button>
          ))}
        </nav>
      </div>

      {/* Dynamic Category Grid */}
      {renderCategoryGrid()}

      {variant === "homepage" && !isExpanded && (
        <div className="text-center mt-8">
          <button
            onClick={() => setIsExpanded(true)}
            className="font-semibold text-sm transition-colors hover:text-gradient-brand"
            style={{ 
              fontFamily: 'Open Sans, sans-serif', 
              fontWeight: '500', 
              color: 'var(--brand-accent-2)' 
            }}
          >
            View All Categories →
          </button>
        </div>
      )}
      
      {variant === "homepage" && isExpanded && (
        <div className="text-center mt-8">
          <button
            onClick={() => setIsExpanded(false)}
            className="font-semibold text-sm transition-colors hover:text-gradient-brand"
            style={{ 
              fontFamily: 'Open Sans, sans-serif', 
              fontWeight: '500', 
              color: 'var(--brand-accent-2)' 
            }}
          >
            ← Show Fewer Categories
          </button>
        </div>
      )}
    </div>
  );
};

export default CategoryBrowsing;