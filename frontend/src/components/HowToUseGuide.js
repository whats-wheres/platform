import React, { useState } from 'react';
import { ChevronDownIcon, ChevronUpIcon } from '@heroicons/react/24/outline';

const HowToUseGuide = () => {
  const [isExpanded, setIsExpanded] = useState(false);

  return (
    <div className="mb-6">
      <div className="bg-white rounded-lg shadow-sm border border-slate-200">
        {/* Collapsible Header */}
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="w-full px-6 py-4 flex items-center justify-between text-left hover:bg-slate-50 transition-colors rounded-lg"
        >
          <div className="flex items-center">
            <span className="text-lg mr-3">📚</span>
            <h3 className="text-lg font-semibold text-slate-900">How to Use This Page</h3>
          </div>
          {isExpanded ? (
            <ChevronUpIcon className="w-5 h-5 text-slate-500" />
          ) : (
            <ChevronDownIcon className="w-5 h-5 text-slate-500" />
          )}
        </button>

        {/* Expandable Content */}
        {isExpanded && (
          <div className="px-6 pb-6 border-t border-slate-100">
            <div className="space-y-6 mt-6">
              
              {/* Quick Start Guide */}
              <div>
                <h4 className="text-lg font-semibold text-slate-900 mb-4 flex items-center">
                  <span className="mr-2">🚀</span>
                  Quick Start Guide
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-blue-50 p-4 rounded-lg border-l-4 border-blue-400">
                    <h5 className="font-semibold text-blue-900 mb-2">1. Search for Data</h5>
                    <ul className="text-blue-800 text-sm space-y-1">
                      <li>• Use the search bar above for keywords or locations</li>
                      <li>• Try: "elevation data", "Manchester", or "OS Open Roads"</li>
                      <li>• Pan and zoom the map to explore different areas</li>
                    </ul>
                  </div>
                  <div className="bg-green-50 p-4 rounded-lg border-l-4 border-green-400">
                    <h5 className="font-semibold text-green-900 mb-2">2. Filter Results</h5>
                    <ul className="text-green-800 text-sm space-y-1">
                      <li>• Use filters on the left to narrow down results</li>
                      <li>• Select multiple options in each filter category</li>
                      <li>• Filters combine intelligently across categories</li>
                    </ul>
                  </div>
                  <div className="bg-purple-50 p-4 rounded-lg border-l-4 border-purple-400">
                    <h5 className="font-semibold text-purple-900 mb-2">3. Explore the Map</h5>
                    <ul className="text-purple-800 text-sm space-y-1">
                      <li>• Dataset coverage areas are shown as colored shapes</li>
                      <li>• Click on shapes to see dataset details</li>
                      <li>• Use "View on Map" buttons to zoom to datasets</li>
                    </ul>
                  </div>
                  <div className="bg-orange-50 p-4 rounded-lg border-l-4 border-orange-400">
                    <h5 className="font-semibold text-orange-900 mb-2">4. Access Data</h5>
                    <ul className="text-orange-800 text-sm space-y-1">
                      <li>• Click "Access Data" buttons to visit data sources</li>
                      <li>• Open data is usually free to download</li>
                      <li>• Commercial data may require licensing</li>
                    </ul>
                  </div>
                </div>
              </div>

              {/* Search Tips */}
              <div>
                <h4 className="text-lg font-semibold text-slate-900 mb-4 flex items-center">
                  <span className="mr-2">💡</span>
                  Search Tips
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <h5 className="font-medium text-slate-700 mb-3">Text-Based Searches</h5>
                    <div className="space-y-2">
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"elevation" →</span> Digital elevation models
                      </div>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"OS Open Roads" →</span> Specific dataset
                      </div>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"climate data" →</span> Weather datasets
                      </div>
                    </div>
                  </div>
                  <div>
                    <h5 className="font-medium text-slate-700 mb-3">Location-Based Searches</h5>
                    <div className="space-y-2">
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"Manchester" →</span> Data covering Manchester
                      </div>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"M1 1AA" →</span> Data near postcode
                      </div>
                      <div className="bg-slate-100 p-3 rounded font-mono text-sm">
                        <span className="text-slate-600">"Peak District" →</span> Regional coverage
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Understanding Results */}
              <div>
                <h4 className="text-lg font-semibold text-slate-900 mb-4 flex items-center">
                  <span className="mr-2">📊</span>
                  Understanding Your Results
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="bg-slate-50 p-4 rounded">
                    <h5 className="font-semibold text-slate-900 mb-2">Data Types</h5>
                    <ul className="text-sm text-slate-600 space-y-1">
                      <li><span className="w-2 h-2 bg-green-400 rounded-full inline-block mr-2"></span>Vector - Points, lines, polygons</li>
                      <li><span className="w-2 h-2 bg-red-400 rounded-full inline-block mr-2"></span>Raster - Imagery, elevation maps</li>
                      <li><span className="w-2 h-2 bg-blue-400 rounded-full inline-block mr-2"></span>Other - Time series, 3D, tabular</li>
                    </ul>
                  </div>
                  <div className="bg-slate-50 p-4 rounded">
                    <h5 className="font-semibold text-slate-900 mb-2">Coverage Indicators</h5>
                    <ul className="text-sm text-slate-600 space-y-1">
                      <li><span className="text-green-600 font-medium">✓ Full Coverage</span> - Includes your search area</li>
                      <li><span className="text-yellow-600 font-medium">◐ Partial Coverage</span> - Overlaps search area</li>
                      <li><span className="text-gray-500 font-medium">○ Nearby</span> - Close to search area</li>
                    </ul>
                  </div>
                  <div className="bg-slate-50 p-4 rounded">
                    <h5 className="font-semibold text-slate-900 mb-2">Licensing</h5>
                    <ul className="text-sm text-slate-600 space-y-1">
                      <li><strong>Open:</strong> Free to use and download</li>
                      <li><strong>Commercial:</strong> Requires license purchase</li>
                      <li><strong>Restricted:</strong> Limited usage terms</li>
                    </ul>
                  </div>
                </div>
              </div>

              {/* View Modes */}
              <div>
                <h4 className="text-lg font-semibold text-slate-900 mb-4 flex items-center">
                  <span className="mr-2">👀</span>
                  Viewing Your Results
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-slate-50 p-4 rounded-lg">
                    <h5 className="font-semibold text-slate-900 mb-3 flex items-center">
                      <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                      </svg>
                      Cards View
                    </h5>
                    <p className="text-slate-600 text-sm">
                      Rich visual cards showing dataset details, spatial relationships, and quick access to formats. Best for browsing and comparing datasets.
                    </p>
                  </div>
                  <div className="bg-slate-50 p-4 rounded-lg">
                    <h5 className="font-semibold text-slate-900 mb-3 flex items-center">
                      <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                      Table View
                    </h5>
                    <p className="text-slate-600 text-sm">
                      Compact table format with sortable columns and pagination. Ideal for quickly scanning many datasets and comparing specific attributes.
                    </p>
                  </div>
                </div>
              </div>

            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default HowToUseGuide;