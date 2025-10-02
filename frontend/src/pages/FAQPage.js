import React, { useState } from 'react';
import { ChevronDownIcon, ChevronUpIcon } from '@heroicons/react/24/outline';

const FAQPage = () => {
  const [openSection, setOpenSection] = useState(null);

  const toggleSection = (sectionId) => {
    setOpenSection(openSection === sectionId ? null : sectionId);
  };

  const faqSections = [
    {
      id: 'general',
      title: 'General Questions',
      questions: [
        {
          question: 'What is the WhatsWhere GIS Platform?',
          answer: 'The WhatsWhere GIS Platform is a comprehensive geospatial data discovery platform that aggregates and indexes GIS datasets from multiple sources including NASA, USGS, Ordnance Survey, and OpenStreetMap. It provides intelligent search capabilities and seamless access to geospatial data through both a web interface and REST API.'
        },
        {
          question: 'Who can use this platform?',
          answer: 'Our platform is designed for anyone working with geospatial data, including researchers, government agencies, businesses, developers, and students. We offer a freemium model with generous limits for basic usage and paid tiers for advanced features and higher usage limits.'
        },
        {
          question: 'What types of data can I find?',
          answer: 'You can discover various types of geospatial datasets including satellite imagery, elevation data, administrative boundaries, environmental data, weather information, geological surveys, and more. Our platform currently indexes over 735 datasets from multiple authoritative sources with support for 15+ data formats including GeoJSON, Shapefile, GeoTIFF, and KML.'
        },
        {
          question: 'Is the platform free to use?',
          answer: 'Yes, we offer a free tier with generous usage limits suitable for evaluation and basic usage. For professional and enterprise needs, we provide paid subscription tiers through Stripe with increased API limits, advanced features, and priority support.'
        }
      ]
    },
    {
      id: 'technical',
      title: 'Technical Questions',
      questions: [
        {
          question: 'What technologies power the platform?',
          answer: 'Our platform uses a modern technology stack including React 18 for the frontend, Django 4.2 with Django REST Framework for the backend, PostgreSQL with PostGIS and pgvector for spatial data and AI-powered search, Redis for caching, and Docker for deployment. We follow OGC standards for geospatial compliance.'
        },
        {
          question: 'Does the platform provide an API?',
          answer: 'Yes, we provide a comprehensive REST API with tiered access levels. The API follows OGC standards and provides endpoints for dataset search, filtering, and metadata retrieval. API access includes authentication, rate limiting, and usage analytics. Full API documentation is available for developers.'
        },
        {
          question: 'What data formats are supported?',
          answer: 'We support 15+ geospatial data formats including GeoJSON, Shapefile, GeoTIFF, KML, GML, NetCDF, CSV, JSON, XML, WMS, WFS, GeoPackage, MapInfo TAB, ASCII Grid, and more. The platform automatically detects and indexes available formats for each dataset.'
        },
        {
          question: 'How does the AI-powered search work?',
          answer: 'Our platform uses pgvector for semantic similarity search combined with traditional full-text search and advanced geocoding. This includes confidence scoring for search results, bounding box spatial filtering, and international location recognition with country-specific filtering. The search understands geographic context globally and can provide relevant results even when exact keywords don\'t match, with intelligent suggestions based on location patterns and spatial relationships.'
        }
      ]
    },
    {
      id: 'data',
      title: 'Data & Coverage',
      questions: [
        {
          question: 'What geographical areas are covered?',
          answer: 'Our platform provides global coverage with enhanced international geocoding capabilities supporting locations worldwide. We harvest data from global sources like NASA and USGS, with particularly comprehensive coverage of the UK through Ordnance Survey integration. The platform supports international location searches with country-specific filtering and confidence scoring, making it suitable for both UK-focused and global geospatial data discovery.'
        },
        {
          question: 'How often is the data updated?',
          answer: 'Our data harvesters run on scheduled intervals to automatically fetch new datasets and updates from connected sources. The frequency varies by source - some are updated daily, others weekly or monthly depending on the source\'s update schedule. All harvested data includes temporal metadata showing when it was last updated.'
        },
        {
          question: 'Do you store the actual geospatial data files?',
          answer: 'No, we store only metadata about the datasets, not the actual geospatial data files themselves. This allows us to provide fast search and discovery whilst keeping storage requirements minimal. Users access the actual data through the original source providers via the links and access information we provide.'
        },
        {
          question: 'What data sources do you connect to?',
          answer: 'We currently connect to 3+ major data sources including Ordnance Survey (UK national mapping agency), USGS (United States Geological Survey), and OpenStreetMap UK. Additionally, we integrate with global geocoding providers including Nominatim and OpenCage for location enrichment and international place name resolution. We\'re continuously working to add more authoritative geospatial data providers to expand our coverage.'
        }
      ]
    },
    {
      id: 'usage',
      title: 'Usage & Features',
      questions: [
        {
          question: 'How do I search for datasets?',
          answer: 'You can search using our intelligent search bar with text queries, or use our advanced filtering options including spatial extent (bounding box), data type, format, licencing, quality score, and temporal range. We also provide thematic search presets for common use cases like elevation data or satellite imagery.'
        },
        {
          question: 'Can I visualise datasets on a map?',
          answer: 'Yes, our interactive map interface built with Leaflet displays dataset footprints as polygons, allowing you to see the spatial coverage of datasets. You can filter the map view to show only relevant datasets and use drawing tools to define spatial search areas.'
        },
        {
          question: 'What subscription tiers are available?',
          answer: 'We offer a freemium model with four tiers: Free (100 web searches/month, 0 API calls), Starter ($19/month - 500 searches, 1,000 API calls), Pro ($39/month - unlimited searches, 5,000 API calls), and Enterprise ($299/month - unlimited searches, 50,000 API calls). Overage pricing available for API calls beyond monthly limits. Each tier provides different levels of API access, dataset detail, and support. Payment is processed securely through Stripe.'
        },
        {
          question: 'Is there mobile support?',
          answer: 'Yes, our platform features a mobile-first responsive design built with Tailwind CSS. The interface adapts seamlessly to different screen sizes, and all core functionality including search, filtering, and map interaction works on mobile devices.'
        }
      ]
    },
    {
      id: 'support',
      title: 'Support & Community',
      questions: [
        {
          question: 'How can I get help or support?',
          answer: 'For general questions, please refer to our documentation and this FAQ. For technical support, you can contact us through our support channels. Enterprise customers receive priority support with dedicated assistance for integration and usage questions.'
        },
        {
          question: 'Can I contribute to the platform?',
          answer: 'While we don\'t currently have an open-source community contribution model, we welcome feedback, suggestions for new data sources, and partnership opportunities with data providers. Please contact us if you have datasets you\'d like to see included or technical improvements to suggest.'
        },
        {
          question: 'Is there a demo or trial available?',
          answer: 'Yes, you can start using our platform immediately with the free tier, which provides generous limits for evaluation purposes. This allows you to test all core features including search, filtering, map visualisation, and API access before deciding on a paid subscription.'
        },
        {
          question: 'What are the system requirements?',
          answer: 'Our web-based platform works in any modern browser (Chrome, Firefox, Safari, Edge) and requires no software installation. For API integration, you\'ll need the ability to make HTTP requests and handle JSON responses. Our platform is built with modern web standards for broad compatibility.'
        }
      ]
    }
  ];

  const FAQSection = ({ section, isOpen, onToggle }) => (
    <div className="border-b border-gray-200 dark:border-slate-700 stealth:border-slate-800">
      <button
        onClick={onToggle}
        className="flex items-center justify-between w-full py-6 text-left focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-slate-900 stealth:focus:ring-offset-black"
      >
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white stealth:text-slate-200">
          {section.title}
        </h2>
        {isOpen ? (
          <ChevronUpIcon className="h-5 w-5 text-gray-500 dark:text-slate-400 stealth:text-slate-500" />
        ) : (
          <ChevronDownIcon className="h-5 w-5 text-gray-500 dark:text-slate-400 stealth:text-slate-500" />
        )}
      </button>
      
      {isOpen && (
        <div className="pb-6">
          <div className="space-y-6">
            {section.questions.map((qa, index) => (
              <div key={index}>
                <h3 className="font-medium text-gray-900 dark:text-white stealth:text-slate-200 mb-3">
                  {qa.question}
                </h3>
                <p className="text-gray-600 dark:text-slate-300 stealth:text-slate-400 leading-relaxed">
                  {qa.answer}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-slate-900 stealth:bg-black">
      {/* Header */}
      <div className="bg-white dark:bg-slate-800 stealth:bg-slate-900 shadow">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
          <div className="text-center">
            <h1 className="text-4xl font-bold text-gray-900 dark:text-white stealth:text-slate-200 mb-4">
              Frequently Asked Questions
            </h1>
            <p className="text-xl text-gray-600 dark:text-slate-300 stealth:text-slate-400 max-w-2xl mx-auto">
              Find answers to common questions about the WhatsWhere GIS Platform, 
              from getting started to advanced usage and API integration.
            </p>
          </div>
        </div>
      </div>

      {/* FAQ Content */}
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="bg-white dark:bg-slate-800 stealth:bg-slate-900 rounded-lg shadow-sm">
          <div className="px-6 py-2">
            {faqSections.map((section) => (
              <FAQSection
                key={section.id}
                section={section}
                isOpen={openSection === section.id}
                onToggle={() => toggleSection(section.id)}
              />
            ))}
          </div>
        </div>

        {/* Contact Section */}
        <div className="mt-16 bg-blue-50 dark:bg-slate-800 stealth:bg-slate-900 rounded-lg p-8 text-center">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white stealth:text-slate-200 mb-4">
            Still have questions?
          </h2>
          <p className="text-gray-600 dark:text-slate-300 stealth:text-slate-400 mb-6 max-w-2xl mx-auto">
            Can't find the answer you're looking for? Please reach out to our support team 
            and we'll be happy to help with your specific questions or use case.
          </p>
          <a
            href="mailto:support@whats-where.com"
            className="inline-flex items-center px-6 py-3 border border-transparent text-base font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 dark:bg-blue-500 dark:hover:bg-blue-600 stealth:bg-blue-400 stealth:hover:bg-blue-500 transition-colors duration-200"
          >
            Contact Support
          </a>
        </div>
      </div>
    </div>
  );
};

export default FAQPage;