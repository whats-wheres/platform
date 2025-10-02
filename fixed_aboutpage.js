import React from 'react';
import { GlobeAltIcon, MagnifyingGlassIcon, CodeBracketIcon, CpuChipIcon } from '@heroicons/react/24/outline';

const AboutPage = () => {
  const technologies = [
    {
      category: "Frontend",
      items: ["React", "Leaflet", "Tailwind CSS", "React Query"]
    },
    {
      category: "Backend", 
      items: ["Django", "Django REST Framework", "PostGIS", "Celery"]
    },
    {
      category: "Database",
      items: ["PostgreSQL", "PostGIS", "Elasticsearch", "Redis"]
    },
    {
      category: "Infrastructure",
      items: ["Docker", "Docker Compose", "Nginx", "Python"]
    }
  ];

  const features = [
    {
      icon: MagnifyingGlassIcon,
      title: "Advanced Search",
      description: "Powerful full-text search with faceted filtering, spatial queries, and temporal range selection."
    },
    {
      icon: GlobeAltIcon,
      title: "Geospatial Focus",
      description: "Built specifically for geospatial data with native support for spatial queries and map-based visualization."
    },
    {
      icon: CodeBracketIcon,
      title: "Standards Compliant",
      description: "Follows industry standards like STAC (SpatioTemporal Asset Catalog) for metadata structure and interoperability."
    },
    {
      icon: CpuChipIcon,
      title: "Scalable Architecture",
      description: "Modern microservices architecture designed to handle millions of datasets with high performance."
    }
  ];

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Hero Section */}
      <div className="bg-gradient-to-r from-blue-600 to-indigo-700 text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="text-center">
            <GlobeAltIcon className="h-16 w-16 mx-auto mb-6 text-blue-200" />
            <h1 className="text-4xl md:text-6xl font-bold mb-6">
              About GIS Data Platform
            </h1>
            <p className="text-xl md:text-2xl text-blue-100 max-w-3xl mx-auto">
              A modern, scalable platform for discovering and accessing geospatial datasets 
              from organizations worldwide.
            </p>
          </div>
        </div>
      </div>

      {/* Mission Section */}
      <div className="py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-gray-900 mb-6">Our Mission</h2>
            <p className="text-xl text-gray-600 max-w-4xl mx-auto leading-relaxed">
              To democratize access to geospatial data by providing a unified platform that makes 
              it easy to discover, explore, and access high-quality geographic datasets from 
              multiple sources.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-12 items-center">
            <div>
              <h3 className="text-2xl font-bold text-gray-900 mb-6">Why We Built This Platform</h3>
              <div className="space-y-4 text-gray-600">
                <p>
                  Geospatial data is scattered across countless organizations, agencies, and 
                  platforms, each with their own access methods, metadata formats, and discovery 
                  mechanisms.
                </p>
                <p>
                  Our platform solves this problem by harvesting metadata from multiple sources, 
                  normalizing it to common standards, and providing a unified search interface 
                  that makes data discovery intuitive and efficient.
                </p>
              </div>
            </div>
            <div className="bg-white rounded-lg shadow-lg p-8">
              <h4 className="text-lg font-semibold text-gray-900 mb-4">Platform Statistics</h4>
              <div className="space-y-4">
                <div className="flex justify-between">
                  <span className="text-gray-600">Data Sources Connected</span>
                  <span className="font-semibold">12+</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Datasets Indexed</span>
                  <span className="font-semibold">2.5M+</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Data Formats Supported</span>
                  <span className="font-semibold">50+</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Features Section */}
      <div className="bg-white py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-gray-900 mb-4">Platform Features</h2>
            <p className="text-xl text-gray-600 max-w-2xl mx-auto">
              Built with modern technology and best practices to provide a superior 
              data discovery experience.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            {features.map((feature, index) => (
              <div key={index} className="flex items-start p-6">
                <feature.icon className="h-8 w-8 text-blue-600 mr-4 flex-shrink-0 mt-1" />
                <div>
                  <h3 className="text-xl font-semibold text-gray-900 mb-3">
                    {feature.title}
                  </h3>
                  <p className="text-gray-600">
                    {feature.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Technology Stack */}
      <div className="bg-gray-100 py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-gray-900 mb-4">Technology Stack</h2>
            <p className="text-xl text-gray-600 max-w-2xl mx-auto">
              Built with modern, proven technologies optimized for geospatial data and 
              high-performance search capabilities.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {technologies.map((tech, index) => (
              <div key={index} className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4 text-center">
                  {tech.category}
                </h3>
                <ul className="space-y-2">
                  {tech.items.map((item, itemIndex) => (
                    <li key={itemIndex} className="text-gray-600 text-center text-sm">
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default AboutPage;