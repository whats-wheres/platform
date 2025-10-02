import React, { Suspense } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from 'react-query';
import { motion } from 'framer-motion';
import { 
  MagnifyingGlassIcon, 
  MapIcon, 
  ChartBarIcon, 
  GlobeAltIcon,
  ArrowRightIcon 
} from '@heroicons/react/24/outline';
import apiClient from '../utils/api';
import HeroSection from '../components/HeroSection';
import AnimatedBackground from '../components/AnimatedBackground';
import CSSGlobeBackground from '../components/CSSGlobeBackground';
import Section from '../components/Section';
import FeaturesGrid from '../components/FeaturesGrid';
import RecentDatasetsGrid from '../components/RecentDatasetsGrid';

const FeaturedDatasets = React.lazy(() => import('../components/FeaturedDatasets'));
const CategoryBrowsing = React.lazy(() => import('../components/CategoryBrowsing'));

const FEATURES = [
  {
    icon: MagnifyingGlassIcon,
    title: "Advanced Search",
    description: "Search through millions of geospatial datasets with powerful filtering and faceted search capabilities."
  },
  {
    icon: MapIcon,
    title: "Interactive Maps",
    description: "Preview datasets directly on interactive maps with spatial search and data visualisation."
  },
  {
    icon: ChartBarIcon,
    title: "Rich Metadata",
    description: "Detailed metadata following industry standards like STAC for comprehensive dataset discovery."
  },
  {
    icon: GlobeAltIcon,
    title: "Global Coverage",
    description: "Access datasets from multiple sources and organisations worldwide in one unified platform."
  }
];

/**
 * HomePage component - Main landing page for the GIS Data Platform
 * 
 * Features:
 * - Hero section with search functionality and platform statistics
 * - Features overview with animated cards
 * - Recent datasets grid with loading and error states
 * - Trending datasets section
 * - Most popular datasets section
 * - API status section with documentation links
 * 
 * @returns {JSX.Element} The complete homepage layout
 */
const HomePage = () => {
  const navigate = useNavigate();


  // Fetch API status and statistics
  const { error: apiError } = useQuery('apiStatus',
    () => fetch('/health').then(res => res.json()),
    { refetchInterval: 30000 }
  );

  const { data: statsData, isLoading: statsLoading, error: statsError } = useQuery('statistics', 
    () => apiClient.get('/datasets/datasets/statistics/').then(res => res.data)
  );

  const { data: recentDatasets, isLoading: recentLoading, error: recentError } = useQuery('recentDatasets',
    () => apiClient.get('/datasets/datasets/?page_size=6').then(res => res.data)
  );

  const handleSearch = (searchData) => {
    if (searchData.query) {
      // Route location queries to location parameter, regular queries to q parameter
      if (searchData.isLocation) {
        navigate(`/explore?location=${encodeURIComponent(searchData.query)}`);
      } else {
        navigate(`/explore?q=${encodeURIComponent(searchData.query)}`);
      }
    }
  };

  return (
    <main className="min-h-screen relative" style={{ backgroundColor: 'rgba(255, 255, 255, 0.02)' }}>
      {/* Unified Animated Background for entire homepage */}
      <AnimatedBackground theme="tech" opacity={0.12} speed={10} />

      <CSSGlobeBackground
        opacity={0.08}
        rotationSpeed={0.002}
        showParticles={true}
        className="z-[2]"
        debug={false}
      />

      <div className="relative z-10">
        {/* Hero Section */}
        <HeroSection
          onSearch={handleSearch}
          statistics={statsData ?? {}}
          isLoading={statsLoading}
          error={statsError}
        />

        {/* Features Section */}
        <Section
          id="features"
          title={<>Powerful Tools for <span className="text-gradient-brand">Geospatial Discovery</span></>}
          subtitle="Our platform combines advanced search capabilities with intuitive visualisation tools to help you find and analyse the geospatial data you need."
          centerContent={true}
          ariaLabel="Platform features and capabilities"
        >
          <FeaturesGrid features={FEATURES} />
        </Section>

        {/* Category Browsing Section */}
        <Section
          id="categories"
          title={<>Discover by <span className="text-gradient-brand">Category</span></>}
          subtitle="Browse datasets organised by type, topic, and access method to find exactly what you need"
          centerContent={true}
          ariaLabel="Dataset category browsing"
        >
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            viewport={{ once: true }}
          >
            <Suspense fallback={
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6" role="status" aria-label="Loading dataset categories">
                {[...Array(8)].map((_, i) => (
                  <div key={i} className="rounded-lg p-6 animate-pulse" style={{ background: 'var(--brand-bg-elevated)' }}>
                    <div className="h-6 rounded mb-4" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                    <div className="h-4 rounded mb-2" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                    <div className="h-4 rounded w-2/3" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                  </div>
                ))}
              </div>
            }>
              <CategoryBrowsing
                variant="homepage"
                showTitle={false}
                limit={8}
                className="mb-8"
              />
            </Suspense>
          </motion.div>
        </Section>

        {/* Recent Datasets */}
        <Section
          id="recent-datasets"
          title={<>Recently Added <span className="text-gradient-brand">Datasets</span></>}
          subtitle="Explore our latest additions to the geospatial data collection"
          centerContent={true}
          ariaLabel="Recently added datasets showcase"
        >
          <RecentDatasetsGrid
            datasets={recentDatasets}
            isLoading={recentLoading}
            error={recentError}
          />

          <motion.div
            className="text-center mt-12"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            viewport={{ once: true }}
          >
            <Link
              to="/explore"
              className="btn-primary text-lg px-8 py-4 inline-flex items-center justify-center group"
              aria-label="View all datasets in our collection"
            >
              View All Datasets
              <ArrowRightIcon className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" aria-hidden="true" />
            </Link>
          </motion.div>
        </Section>

        {/* Featured Datasets Section */}
        <Section
          id="featured-datasets"
          title={<>Curated <span className="text-gradient-brand">Featured</span> Datasets</>}
          subtitle="Hand-picked high-quality datasets that showcase the best of our collection"
          centerContent={true}
          ariaLabel="Featured datasets collection"
        >
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            viewport={{ once: true }}
          >
            <Suspense fallback={
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8" role="status" aria-label="Loading featured datasets">
                {[...Array(6)].map((_, i) => (
                  <div key={i} className="rounded-lg p-6 animate-pulse" style={{ background: 'var(--brand-bg-elevated)' }}>
                    <div className="h-6 rounded mb-4" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                    <div className="h-4 rounded mb-2" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                    <div className="h-4 rounded w-2/3" style={{ background: 'rgba(232, 232, 232, 0.1)' }}></div>
                  </div>
                ))}
              </div>
            }>
              <FeaturedDatasets
                limit={6}
                showTitle={false}
                className="mb-8"
                showDescription={true}
                cardStyle="default"
              />
            </Suspense>
          </motion.div>

          <motion.div
            className="text-center mt-12"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            viewport={{ once: true }}
          >
            <Link
              to="/explore?featured=true"
              className="btn-primary text-lg px-8 py-4 inline-flex items-center justify-center group"
              aria-label="Browse all featured datasets"
            >
              Explore All Featured Datasets
              <ArrowRightIcon className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" aria-hidden="true" />
            </Link>
          </motion.div>
        </Section>

        {/* Get Started Section */}
        <Section
          id="get-started"
          title={<>Ready to <span className="text-gradient-brand">Get Started?</span></>}
          subtitle="Access our comprehensive API to integrate geospatial data into your applications."
          centerContent={true}
          ariaLabel="Getting started with our platform"
        >
          <motion.div
            className="flex flex-col sm:flex-row gap-4 justify-center"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            viewport={{ once: true }}
          >
            <Link
              to="/docs"
              className="btn-primary text-lg px-8 py-4 inline-flex items-center justify-center group"
              aria-label="Access comprehensive API documentation"
            >
              View API Documentation
              <ArrowRightIcon className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" aria-hidden="true" />
            </Link>
            <Link
              to="/explore"
              className="btn-secondary text-lg px-8 py-4 inline-flex items-center justify-center group"
              aria-label="Try our search API functionality"
            >
              Try the Search API
              <ArrowRightIcon className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" aria-hidden="true" />
            </Link>
          </motion.div>

          {/* Show API error if needed */}
          {apiError && (
            <motion.div
              className="mt-8 max-w-md mx-auto"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.4 }}
              role="alert"
              aria-live="polite"
            >
              <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
                <p className="text-red-600 dark:text-red-300 text-sm">
                  API connection limited - some features may be unavailable
                </p>
              </div>
            </motion.div>
          )}
        </Section>
      </div>
    </main>
  );
};

export default HomePage;
