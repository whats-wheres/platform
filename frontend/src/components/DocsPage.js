import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';

const DocsPage = () => {
  const [activeSection, setActiveSection] = useState('overview');

  const sections = [
    { id: 'overview', title: 'Overview', icon: '📋' },
    { id: 'getting-started', title: 'Getting Started', icon: '🚀' },
    { id: 'search', title: 'Search & Discovery', icon: '🔍' },
    { id: 'api', title: 'API Reference', icon: '🔧' },
    { id: 'faq', title: 'FAQ', icon: '❓' }
  ];

  const scrollToSection = (sectionId) => {
    setActiveSection(sectionId);
    const element = document.getElementById(sectionId);
    if (element) {
      element.scrollIntoView({ behavior: 'smooth' });
    }
  };

  // Add scroll tracking with intersection observer
  useEffect(() => {
    const observerOptions = {
      root: null,
      rootMargin: '-20% 0px -60% 0px',
      threshold: 0.3
    };

    const observerCallback = (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          setActiveSection(entry.target.id);
        }
      });
    };

    const observer = new IntersectionObserver(observerCallback, observerOptions);

    // Observe all sections
    sections.forEach(section => {
      const element = document.getElementById(section.id);
      if (element) {
        observer.observe(element);
      }
    });

    return () => {
      sections.forEach(section => {
        const element = document.getElementById(section.id);
        if (element) {
          observer.unobserve(element);
        }
      });
    };
  }, [sections]);

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--brand-bg)' }}>
      {/* Header */}
      <div className="py-16" style={{ background: 'var(--gradient-subtle)' }}>
        <div className="w-full px-6 xl:px-12">
          <div className="text-center">
            <h1 className="text-4xl lg:text-5xl font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>
              Documentation
            </h1>
            <p className="text-xl font-secondary max-w-3xl mx-auto" style={{ color: 'var(--brand-fg-muted)' }}>
              Everything you need to know about using What's Where to discover and access geospatial data
            </p>
          </div>
        </div>
      </div>

      <div className="w-full px-6 xl:px-12 py-12">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* Sidebar Navigation */}
          <div className="lg:col-span-1">
            <div className="sticky top-8">
              <nav className="rounded-lg shadow-brand p-4" style={{ 
                backgroundColor: 'var(--brand-bg-elevated)', 
                border: '1px solid rgba(232, 232, 232, 0.1)' 
              }}>
                <h3 className="font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>Contents</h3>
                <ul className="space-y-2">
                  {sections.map(section => (
                    <li key={section.id}>
                      <button
                        onClick={() => scrollToSection(section.id)}
                        className={`w-full text-left flex items-center px-3 py-2 rounded-md text-sm transition-colors font-secondary ${
                          activeSection === section.id
                            ? 'font-medium'
                            : 'hover:opacity-80'
                        }`}
                        style={{
                          backgroundColor: activeSection === section.id ? 'rgba(184, 138, 244, 0.1)' : 'transparent',
                          color: activeSection === section.id ? 'var(--brand-accent-1)' : 'var(--brand-fg-muted)',
                        }}
                      >
                        <span className="mr-2">{section.icon}</span>
                        {section.title}
                      </button>
                    </li>
                  ))}
                </ul>
              </nav>
            </div>
          </div>

          {/* Main Content */}
          <div className="lg:col-span-3">
            <div className="rounded-lg shadow-brand p-8 space-y-12" style={{ 
              backgroundColor: 'var(--brand-bg-elevated)', 
              border: '1px solid rgba(232, 232, 232, 0.15)',
              color: 'var(--brand-fg-muted)' 
            }}>
              
              {/* Overview Section */}
              <section id="overview" className="scroll-mt-8">
                <h2 className="text-3xl font-primary font-medium mb-6 flex items-center" style={{ color: 'var(--brand-fg)' }}>
                  <span className="mr-3">📋</span>
                  Overview
                </h2>
                <div className="max-w-none">
                  <p className="text-lg font-secondary mb-6" style={{ color: 'var(--brand-fg)' }}>
                    What's Where is a comprehensive geospatial data discovery platform that helps you find, explore, and access geographic datasets from multiple sources.
                  </p>
                  
                  <h3 className="text-xl font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>What We Do</h3>
                  <ul className="list-disc pl-6 font-secondary space-y-2" style={{ color: 'var(--brand-fg-muted)' }}>
                    <li><strong>Data Discovery:</strong> Search through thousands of geospatial datasets using text, location, or map-based queries</li>
                    <li><strong>Metadata Catalog:</strong> We store comprehensive metadata about datasets without hosting the actual data files</li>
                    <li><strong>Interactive Maps:</strong> Visualize dataset coverage areas and filter by data type, licensing, and other criteria</li>
                    <li><strong>Multi-Source Access:</strong> Connect to data from Ordnance Survey, OpenStreetMap, commercial providers, and more</li>
                  </ul>

                  <h3 className="text-xl font-primary font-medium mt-8 mb-4" style={{ color: 'var(--brand-fg)' }}>Key Features</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-6">
                    <div className="p-4 rounded-lg" style={{ backgroundColor: 'rgba(184, 138, 244, 0.1)' }}>
                      <h4 className="font-primary font-medium mb-2" style={{ color: 'var(--brand-accent-1)' }}>🗺️ Interactive Maps</h4>
                      <p className="font-secondary text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Explore datasets visually with layer controls and spatial filtering</p>
                    </div>
                    <div className="p-4 rounded-lg" style={{ backgroundColor: 'rgba(155, 177, 214, 0.1)' }}>
                      <h4 className="font-primary font-medium mb-2" style={{ color: 'var(--brand-accent-2)' }}>🔍 Smart Search</h4>
                      <p className="font-secondary text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Find data using natural language, postcodes, or coordinates</p>
                    </div>
                    <div className="p-4 rounded-lg" style={{ backgroundColor: 'rgba(107, 255, 37, 0.1)' }}>
                      <h4 className="font-primary font-medium mb-2" style={{ color: 'var(--brand-accent-3)' }}>📊 Data Types</h4>
                      <p className="font-secondary text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Vector, raster, time series, 3D, and tabular datasets</p>
                    </div>
                    <div className="p-4 rounded-lg" style={{ backgroundColor: 'rgba(184, 138, 244, 0.1)' }}>
                      <h4 className="font-primary font-medium mb-2" style={{ color: 'var(--brand-accent-1)' }}>🔗 Direct Access</h4>
                      <p className="font-secondary text-sm" style={{ color: 'var(--brand-fg-muted)' }}>Links directly to original data sources and providers</p>
                    </div>
                  </div>
                </div>
              </section>

              {/* Getting Started Section */}
              <section id="getting-started" className="scroll-mt-8">
                <h2 className="text-3xl font-bold text-slate-900 mb-6 flex items-center">
                  <span className="mr-3">🚀</span>
                  Getting Started
                </h2>
                <div className="prose prose-slate max-w-none">
                  <h3 className="text-xl font-semibold text-slate-900 mb-4">Quick Start Guide</h3>
                  
                  <div className="bg-slate-50 p-6 rounded-lg mb-6">
                    <h4 className="font-semibold text-slate-900 mb-3">Method 1: Homepage Search</h4>
                    <ol className="list-decimal pl-6 font-secondary space-y-2">
                      <li>Visit the <Link to="/" className="text-blue-600 hover:underline">homepage</Link></li>
                      <li>Enter your search term in the main search bar (e.g., "elevation data", "OS Terrain", "Manchester")</li>
                      <li>Select from autocomplete suggestions or press Enter</li>
                      <li>Browse results on the dedicated search page</li>
                    </ol>
                  </div>

                  <div className="bg-slate-50 p-6 rounded-lg mb-6">
                    <h4 className="font-semibold text-slate-900 mb-3">Method 2: Interactive Map</h4>
                    <ol className="list-decimal pl-6 font-secondary space-y-2">
                      <li>Use the interactive map on the homepage</li>
                      <li>Pan and zoom to your area of interest</li>
                      <li>Use layer controls to filter by data type (Vector, Raster, etc.)</li>
                      <li>Click on dataset footprints to view details</li>
                    </ol>
                  </div>

                  <h3 className="text-xl font-semibold text-slate-900 mt-8 mb-4">Understanding Search Results</h3>
                  <p className="font-secondary mb-4">Search results include:</p>
                  <ul className="list-disc pl-6 font-secondary space-y-2">
                    <li><strong>Dataset Title & Description:</strong> Clear identification of what the data contains</li>
                    <li><strong>Data Type:</strong> Vector (points/polygons), Raster (imagery), Time Series, 3D, or Tabular</li>
                    <li><strong>Source:</strong> Original data provider (e.g., Ordnance Survey)</li>
                    <li><strong>Licensing:</strong> Open data or commercial licensing requirements</li>
                    <li><strong>Formats:</strong> Available file formats (Shapefile, GeoTIFF, GeoJSON, etc.)</li>
                    <li><strong>Coverage Area:</strong> Geographic extent shown on the map</li>
                  </ul>
                </div>
              </section>

              {/* Search & Discovery Section */}
              <section id="search" className="scroll-mt-8">
                <h2 className="text-3xl font-bold text-slate-900 mb-6 flex items-center">
                  <span className="mr-3">🔍</span>
                  Search & Discovery
                </h2>
                <div className="prose prose-slate max-w-none">
                  <h3 className="text-xl font-semibold text-slate-900 mb-4">Search Types</h3>
                  
                  <div className="space-y-6">
                    <div className="border-l-4 border-blue-500 pl-6">
                      <h4 className="font-semibold text-slate-900 mb-2">Text Search</h4>
                      <p className="font-secondary mb-2">Search by keywords, dataset names, or descriptions:</p>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <div>"elevation" → Digital elevation models</div>
                        <div>"OS Open Roads" → Specific Ordnance Survey dataset</div>
                        <div>"climate data" → Weather and climate datasets</div>
                      </div>
                    </div>

                    <div className="border-l-4 border-green-500 pl-6">
                      <h4 className="font-semibold text-slate-900 mb-2">Location Search</h4>
                      <p className="font-secondary mb-2">Find data by geographic location:</p>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <div>"Manchester" → Datasets covering Manchester</div>
                        <div>"M1 1AA" → Data near specific postcode</div>
                        <div>"Peak District" → Regional data coverage</div>
                      </div>
                    </div>

                    <div className="border-l-4 border-purple-500 pl-6">
                      <h4 className="font-semibold text-slate-900 mb-2">Map-Based Discovery</h4>
                      <p className="font-secondary mb-2">Explore data visually:</p>
                      <ul className="list-disc pl-6 font-secondary space-y-1">
                        <li>Pan and zoom to areas of interest</li>
                        <li>Toggle layer visibility (Vector, Raster, etc.)</li>
                        <li>Click dataset footprints for details</li>
                        <li>Filter by licensing type</li>
                      </ul>
                    </div>
                  </div>

                  <h3 className="text-xl font-semibold text-slate-900 mt-8 mb-4">Advanced Filtering</h3>
                  <p className="font-secondary mb-4">Refine your search results using filters:</p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="bg-slate-50 p-4 rounded">
                      <h4 className="font-semibold text-slate-900 mb-2">Data Type</h4>
                      <ul className="text-sm font-secondary space-y-1">
                        <li>📍 Vector - Points, lines, polygons</li>
                        <li>🗺️ Raster - Satellite imagery, elevation</li>
                        <li>📊 Time Series - Temporal datasets</li>
                        <li>🏢 3D - Building models, terrain</li>
                        <li>📋 Tabular - Spreadsheet data</li>
                      </ul>
                    </div>
                    <div className="bg-slate-50 p-4 rounded">
                      <h4 className="font-semibold text-slate-900 mb-2">Other Filters</h4>
                      <ul className="text-sm font-secondary space-y-1">
                        <li><strong>Licensing:</strong> Open vs. Commercial</li>
                        <li><strong>Source:</strong> Data provider</li>
                        <li><strong>Format:</strong> File type preferences</li>
                        <li><strong>Quality:</strong> Dataset quality scores</li>
                      </ul>
                    </div>
                  </div>
                </div>
              </section>

              {/* API Reference Section */}
              <section id="api" className="scroll-mt-8">
                <h2 className="text-3xl font-bold text-slate-900 mb-6 flex items-center">
                  <span className="mr-3">🔧</span>
                  API Reference
                </h2>
                <div className="prose prose-slate max-w-none">
                  <p className="text-lg font-secondary mb-6">
                    Access What's Where? programmatically using our enhanced REST API with comprehensive search, recommendations, and analytics.
                  </p>

                  <h3 className="text-xl font-semibold text-slate-900 mb-4">Base URL</h3>
                  <div className="bg-slate-900 text-green-400 p-4 rounded font-mono">
                    /api/datasets/datasets/
                  </div>
                  <p className="font-secondary mt-2 text-sm">
                    All endpoints are relative to your deployment URL. For local development: <code>http://localhost:8000</code>
                  </p>

                  <h3 className="text-xl font-semibold text-slate-900 mt-8 mb-4">Core Endpoints</h3>
                  
                  <div className="space-y-6">
                    {/* Enhanced Search */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-green-100 text-green-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/explore/</h4>
                      </div>
                      <p className="font-secondary mb-4">Enhanced search with full-text search, spatial filtering, and geocoding capabilities.</p>
                      <div className="bg-slate-50 p-4 rounded">
                        <h5 className="font-medium text-slate-900 mb-3">Key Parameters:</h5>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm font-secondary">
                          <div><code className="text-blue-600">q</code> - Text search (title, description, keywords)</div>
                          <div><code className="text-blue-600">location</code> - Postcode, address, place name</div>
                          <div><code className="text-blue-600">bbox</code> - Spatial bounding box</div>
                          <div><code className="text-blue-600">data_type</code> - vector, raster, timeseries, 3d</div>
                          <div><code className="text-blue-600">licensing</code> - open, commercial, restricted</div>
                          <div><code className="text-blue-600">min_quality</code> - Quality score (0-100)</div>
                          <div><code className="text-blue-600">temporal_start/end</code> - Date filters</div>
                          <div><code className="text-blue-600">limit</code> - Results limit (max 100)</div>
                        </div>
                      </div>
                    </div>

                    {/* Recommendations */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-blue-100 text-blue-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/recommendations/</h4>
                        <span className="bg-green-100 text-green-800 px-2 py-1 rounded text-xs ml-2">NEW</span>
                      </div>
                      <p className="font-secondary mb-4">Get personalized dataset recommendations based on preferences and quality metrics.</p>
                      <div className="bg-slate-50 p-4 rounded">
                        <h5 className="font-medium text-slate-900 mb-3">Parameters:</h5>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm font-secondary">
                          <div><code className="text-blue-600">data_type</code> - Preferred data type</div>
                          <div><code className="text-blue-600">location</code> - Area of interest</div>
                          <div><code className="text-blue-600">limit</code> - Number of recommendations (max 20)</div>
                        </div>
                      </div>
                    </div>

                    {/* Popular Datasets */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-purple-100 text-purple-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/popular/</h4>
                        <span className="bg-green-100 text-green-800 px-2 py-1 rounded text-xs ml-2">NEW</span>
                      </div>
                      <p className="font-secondary mb-4">Discover the most popular datasets based on download and view counts.</p>
                      <div className="bg-slate-50 p-4 rounded">
                        <h5 className="font-medium text-slate-900 mb-3">Parameters:</h5>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm font-secondary">
                          <div><code className="text-blue-600">period</code> - week, month, all</div>
                          <div><code className="text-blue-600">limit</code> - Number of results (max 50)</div>
                        </div>
                      </div>
                    </div>

                    {/* Browse All Datasets */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-orange-100 text-orange-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/</h4>
                      </div>
                      <p className="font-secondary mb-4">Browse all datasets with optional filtering. Includes facets for dynamic filtering options.</p>
                      <div className="bg-slate-50 p-4 rounded">
                        <h5 className="font-medium text-slate-900 mb-3">Key Features:</h5>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm font-secondary">
                          <div><strong>Facets:</strong> Dynamic filter options based on available data</div>
                          <div><strong>Pagination:</strong> Standard pagination support</div>
                          <div><strong>Filtering:</strong> Basic filtering by data type, licensing, etc.</div>
                          <div><strong>Consistent Response:</strong> Same format as search endpoints</div>
                        </div>
                        <div className="mt-3 text-sm font-secondary">
                          <strong>Response includes:</strong> <code>results</code>, <code>count</code>, and <code>facets</code> fields for consistent frontend handling.
                        </div>
                      </div>
                    </div>

                    {/* Statistics */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-green-100 text-green-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/statistics/</h4>
                      </div>
                      <p className="font-secondary">Get comprehensive platform statistics including counts, sources, and temporal ranges.</p>
                    </div>

                    {/* Dataset Details */}
                    <div className="border border-slate-200 rounded-lg p-6">
                      <div className="flex items-center mb-3">
                        <span className="bg-green-100 text-green-800 px-3 py-1 rounded-full text-xs font-mono mr-3">GET</span>
                        <h4 className="font-semibold text-slate-900">/{'{id}'}/</h4>
                      </div>
                      <p className="font-secondary">Get detailed information about a specific dataset including full metadata.</p>
                    </div>
                  </div>

                  <h3 className="text-xl font-semibold text-slate-900 mt-8 mb-4">Example Requests</h3>
                  <div className="space-y-4">
                    <div>
                      <h5 className="font-medium text-slate-700 mb-2">Browse all datasets with facets:</h5>
                      <div className="bg-slate-900 text-green-400 p-4 rounded font-mono text-sm">
                        <div className="text-gray-400"># Browse mode with filtering and facets</div>
                        <div>curl "/api/datasets/datasets/?data_type=vector&limit=20"</div>
                      </div>
                    </div>

                    <div>
                      <h5 className="font-medium text-slate-700 mb-2">Search for boundary data near London:</h5>
                      <div className="bg-slate-900 text-green-400 p-4 rounded font-mono text-sm">
                        <div className="text-gray-400"># Enhanced search with geocoding</div>
                        <div>curl "/api/datasets/datasets/search/?q=boundary&location=London&limit=10"</div>
                      </div>
                    </div>
                    
                    <div>
                      <h5 className="font-medium text-slate-700 mb-2">Get vector data recommendations:</h5>
                      <div className="bg-slate-900 text-green-400 p-4 rounded font-mono text-sm">
                        <div className="text-gray-400"># Personalized recommendations</div>
                        <div>curl "/api/datasets/datasets/recommendations/?data_type=vector&limit=5"</div>
                      </div>
                    </div>
                    
                    <div>
                      <h5 className="font-medium text-slate-700 mb-2">Find popular datasets this month:</h5>
                      <div className="bg-slate-900 text-green-400 p-4 rounded font-mono text-sm">
                        <div className="text-gray-400"># Trending datasets</div>
                        <div>curl "/api/datasets/datasets/popular/?period=month&limit=10"</div>
                      </div>
                    </div>
                  </div>

                  <h3 className="text-xl font-semibold text-slate-900 mt-8 mb-4">Enhanced Response Format</h3>
                  <div className="bg-slate-900 text-green-400 p-4 rounded font-mono text-sm overflow-x-auto">
                    <div className="text-gray-400">{/* Search response with facets and debug info */}</div>
{`{
  "results": [
    {
      "id": "uuid",
      "title": "OS Boundary-Line",
      "description": "Administrative boundaries...",
      "data_type": "vector",
      "licensing": "open",
      "source": "Ordnance Survey",
      "quality_score": 95.0,
      "download_count": 1250,
      "geojson_footprint": {...}
    }
  ],
  "count": 10,
  "total_count": 150,
  "facets": {
    "data_types": [{"data_type": "vector", "count": 85}],
    "licensing": [{"licensing": "open", "count": 120}]
  },
  "query": {
    "text": "boundary",
    "geocoded_location": {
      "lat": 51.5074,
      "lon": -0.1278,
      "display_name": "London, UK"
    }
  },
  "debug": {
    "uk_restriction": "All results restricted to UK coverage"
  }
}`}
                  </div>

                  <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mt-6">
                    <h4 className="font-semibold text-blue-900 mb-2">🚀 New Features</h4>
                    <ul className="text-blue-800 text-sm space-y-1">
                      <li>• <strong>UK-Only Focus:</strong> All datasets restricted to United Kingdom coverage</li>
                      <li>• <strong>Enhanced Search:</strong> PostgreSQL full-text search with ranking</li>
                      <li>• <strong>Smart Recommendations:</strong> Quality and popularity-based suggestions</li>
                      <li>• <strong>Comprehensive Metadata:</strong> ISO 19115 and STAC-compliant fields</li>
                      <li>• <strong>Multiple Data Sources:</strong> OS, USGS, NASA CMR, OpenStreetMap</li>
                    </ul>
                  </div>
                </div>
              </section>

              {/* FAQ Section */}
              <section id="faq" className="scroll-mt-8">
                <h2 className="text-3xl font-bold text-slate-900 mb-6 flex items-center">
                  <span className="mr-3">❓</span>
                  Frequently Asked Questions
                </h2>
                <div className="space-y-6">
                  
                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">Do you store the actual data files?</h3>
                    <p className="font-secondary">
                      No, we only store metadata about datasets. When you find a dataset you need, we provide direct links to the original data source where you can download or access the actual files.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">Is the data free to use?</h3>
                    <p className="font-secondary">
                      It depends on the dataset. We catalog both open data (free to use) and commercial datasets (requiring licenses). Each dataset shows its licensing type clearly. Open data is typically free, while commercial data requires agreements with the original provider.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">How often is the catalog updated?</h3>
                    <p className="font-secondary">
                      We regularly harvest metadata from data providers to keep our catalog current. The frequency varies by source - some are updated daily, others weekly or monthly depending on how often the providers update their catalogs.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">What data sources do you include?</h3>
                    <p className="font-secondary">
                      Currently we include Ordnance Survey open datasets, with plans to add OpenStreetMap, satellite imagery providers, government agencies, and commercial data vendors. Our goal is to be a comprehensive discovery platform for all types of geospatial data.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">Can I suggest new data sources?</h3>
                    <p className="font-secondary">
                      Absolutely! We're always looking to expand our catalog. If you know of valuable geospatial data sources that aren't currently included, please let us know and we'll investigate adding them to our discovery platform.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">How do I access the actual data files?</h3>
                    <p className="font-secondary">
                      Click the "Access Data" button on any dataset to be taken directly to the provider's download page or API. For open data, this is usually immediate. For commercial data, you may need to create an account or purchase a license from the provider.
                    </p>
                  </div>

                  <div className="bg-slate-50 rounded-lg p-6">
                    <h3 className="text-lg font-semibold text-slate-900 mb-3">What file formats are supported?</h3>
                    <p className="font-secondary">
                      We catalog datasets in all common geospatial formats including Shapefile, GeoJSON, GeoTIFF, KML, GML, GeoPackage, MapInfo TAB, CSV with coordinates, and many others. The specific formats available are listed for each dataset.
                    </p>
                  </div>

                </div>
              </section>

            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DocsPage;
