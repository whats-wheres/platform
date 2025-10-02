import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import { MagnifyingGlassIcon, ArrowRightIcon } from '@heroicons/react/24/outline';
import { useNavigate } from 'react-router-dom';
import CountUp from 'react-countup';
import { useScrollAnimation, useTypewriter } from '../hooks/useScrollAnimation';
import SkeletonStats from './SkeletonStats';
import apiClient from '../utils/api';

const HeroSection = ({ onSearch, statistics }) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [mounted, setMounted] = useState(false);
  const [statsData, setStatsData] = useState(null);
  const [isLoadingStats, setIsLoadingStats] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [isUsingCache, setIsUsingCache] = useState(false);
  const [isStaleData, setIsStaleData] = useState(false);
  const navigate = useNavigate();
  
  // Cache management
  const CACHE_KEY = 'dashboard_stats_cache';
  const CACHE_DURATION = 3600000; // 1 hour in milliseconds
  const STALE_CACHE_DURATION = 86400000; // 24 hours - keep stale cache for failover

  // Clear cache if we suspect it has old data structure
  const clearCacheIfOldStructure = () => {
    try {
      const cached = localStorage.getItem(CACHE_KEY);
      if (cached) {
        const { stats } = JSON.parse(cached);
        // Check if data_sources is 0 but API should return 3
        if (stats && stats.data_sources === 0) {
          localStorage.removeItem(CACHE_KEY);
        }
      }
    } catch (error) {
      console.error('Error checking cache structure:', error);
      localStorage.removeItem(CACHE_KEY);
    }
  };
  
  const loadStatistics = useCallback(async () => {
    setIsLoadingStats(true);

    // Try to get fresh data from props or API
    if (statistics) {
      // Data provided via props - process the data same way as API response
      const dataSourcesCount = Object.keys(statistics.data_sources || {}).length;

      const formattedStats = {
        total_datasets: statistics.total_datasets || 0,
        data_sources: dataSourcesCount,
        countries_covered: statistics.countries_covered || 0
      };
      setStatsData(formattedStats);
      setIsLoadingStats(false);
      setIsUsingCache(false);
      setIsStaleData(false);
      cacheStatistics(formattedStats);
    } else {
      // Fetch from API
      try {
        const response = await apiClient.get('/datasets/datasets/statistics/');
        const data = response.data;

        const dataSourcesCount = Object.keys(data.data_sources || {}).length;

        const formattedStats = {
          total_datasets: data.total_datasets || 0,
          data_sources: dataSourcesCount,
          countries_covered: data.countries_covered || 0
        };
        setStatsData(formattedStats);
        setIsUsingCache(false);
        setIsStaleData(false);
        cacheStatistics(formattedStats);
      } catch (error) {
        console.error('Failed to fetch statistics:', error);
        // Fall back to cached data
        loadCachedStatistics();
      } finally {
        setIsLoadingStats(false);
      }
    }
  }, [statistics]);

  // Load cached data on mount
  useEffect(() => {
    setMounted(true);
    clearCacheIfOldStructure();
    loadStatistics();
  }, [statistics, loadStatistics]);
  const { ref: heroRef, isVisible } = useScrollAnimation({
    threshold: 0.1,
    triggerOnce: true,
    delay: 200
  });

  // Animated text for typewriter effect
  const typewriterText = useTypewriter(
    'Access the world\'s most comprehensive geospatial data platform',
    50,
    isVisible
  );

  // Handle search submission
  const handleSearch = (e) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      if (onSearch) {
        onSearch({ query: searchQuery.trim() });
      } else {
        navigate(`/explore?q=${encodeURIComponent(searchQuery.trim())}`);
      }
    }
  };

  // Animation variants for Framer Motion
  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        duration: 0.6,
        staggerChildren: 0.2
      }
    }
  };

  const itemVariants = {
    hidden: { 
      opacity: 0, 
      y: 30,
      scale: 0.95
    },
    visible: {
      opacity: 1,
      y: 0,
      scale: 1,
      transition: {
        duration: 0.6,
        ease: [0.25, 0.46, 0.45, 0.94]
      }
    }
  };

  const cacheStatistics = (stats) => {
    const cacheData = {
      stats,
      timestamp: Date.now()
    };
    localStorage.setItem(CACHE_KEY, JSON.stringify(cacheData));
    setLastUpdated(new Date());
  };

  const loadCachedStatistics = () => {
    try {
      const cached = localStorage.getItem(CACHE_KEY);
      if (cached) {
        const { stats, timestamp } = JSON.parse(cached);
        const age = Date.now() - timestamp;

        // Use cache if it's less than 1 hour old
        if (age < CACHE_DURATION) {
          setStatsData(stats);
          setLastUpdated(new Date(timestamp));
          setIsUsingCache(true);
          setIsStaleData(false);
        } else if (age < STALE_CACHE_DURATION) {
          // Cache is old but within 24 hours - show as stale data
          setStatsData(stats);
          setLastUpdated(new Date(timestamp));
          setIsUsingCache(true);
          setIsStaleData(true);
        } else {
          // Cache is too old, show zeros
          setStatsData({
            total_datasets: 0,
            data_sources: 0,
            countries_covered: 0
          });
          setIsUsingCache(false);
          setIsStaleData(false);
        }
      } else {
        // No cache available, show zeros
        setStatsData({
          total_datasets: 0,
          data_sources: 0,
          countries_covered: 0
        });
        setIsUsingCache(false);
        setIsStaleData(false);
      }
    } catch (error) {
      console.error('Failed to load cached statistics:', error);
      setStatsData({
        total_datasets: 0,
        data_sources: 0,
        countries_covered: 0
      });
      setIsUsingCache(false);
      setIsStaleData(false);
    }
  };

  const formatLastUpdated = () => {
    if (!lastUpdated) return '';
    
    const now = new Date();
    const diff = now - lastUpdated;
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    
    if (minutes < 1) return 'just now';
    if (minutes < 60) return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
    if (hours < 24) return `${hours} hour${hours > 1 ? 's' : ''} ago`;
    return lastUpdated.toLocaleDateString();
  };

  return (
    <header
      ref={heroRef}
      className="relative overflow-hidden"
      role="banner"
      style={{
        background: 'rgba(255, 255, 255, 0.02)',
        backdropFilter: 'blur(5px)',
        minHeight: '100vh'
      }}
    >
      {/* Main content */}
      <div className="relative z-10">
        <motion.div
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 lg:py-32"
          variants={containerVariants}
          initial="hidden"
          animate={isVisible ? "visible" : "hidden"}
        >
          <div className="text-center">
            {/* Main heading */}
            <motion.div variants={itemVariants}>
              <h1 className="text-5xl lg:text-7xl font-primary font-medium tracking-tight mb-6">
                <span className="text-gradient-brand">What's</span>
                <br />
                <span className="text-gradient-brand">Where?</span>
              </h1>
            </motion.div>

            {/* Animated subtitle */}
            <motion.div variants={itemVariants}>
              <p className="text-xl lg:text-2xl max-w-4xl mx-auto mb-12 leading-relaxed font-secondary" style={{ color: 'var(--brand-fg)' }}>
                {typewriterText}
                <motion.span
                  animate={{ opacity: [1, 0, 1] }}
                  transition={{ duration: 1, repeat: Infinity }}
                  className="inline-block w-1 h-6 ml-1 bg-brand-accent-3"
                  style={{ backgroundColor: 'var(--brand-accent-3)' }}
                />
              </p>
            </motion.div>

            {/* Search bar */}
            <motion.div variants={itemVariants} className="max-w-2xl mx-auto mb-16">
              <div role="search" aria-label="Dataset search">
                <form onSubmit={handleSearch}>
                  <div className="search-container-unified" style={{
                    background: 'rgba(255, 255, 255, 0.1)',
                    backdropFilter: 'blur(10px)',
                    border: '1px solid rgba(232, 232, 232, 0.3)'
                  }}>
                    <label htmlFor="hero-search-input" className="sr-only">
                      Search for datasets, keywords, or locations
                    </label>
                    <input
                      id="hero-search-input"
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search for datasets, keywords, or locations..."
                      className="search-input-unified transition-all"
                      style={{
                        background: 'transparent',
                        color: 'var(--brand-fg)'
                      }}
                      aria-describedby="search-help"
                    />
                    <div id="search-help" className="sr-only">
                      Enter keywords, dataset names, or location names to find relevant geospatial data
                    </div>
                    <motion.button
                      type="submit"
                      className="search-button-unified group"
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      aria-label="Submit search query"
                    >
                      <MagnifyingGlassIcon aria-hidden="true" />
                      <span className="hidden sm:inline">
                        Search
                      </span>
                      <ArrowRightIcon
                        className="transition-transform group-hover:translate-x-1"
                        style={{
                          width: 'var(--spacing-lg)',
                          height: 'var(--spacing-lg)'
                        }}
                        aria-hidden="true"
                      />
                    </motion.button>
                  </div>
                </form>
              </div>
            </motion.div>

            {/* Statistics */}
            <motion.div variants={itemVariants}>
              {isLoadingStats ? (
                <SkeletonStats />
              ) : (
                <>
                  <section aria-labelledby="platform-stats-heading">
                    <h2 id="platform-stats-heading" className="sr-only">Platform Statistics</h2>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-8 max-w-4xl mx-auto">
                      <motion.div
                        className="text-center"
                        whileHover={{ scale: 1.05, y: -5 }}
                        transition={{ duration: 0.2 }}
                      >
                        <div className="text-4xl lg:text-5xl font-primary font-medium text-gradient-brand mb-2" aria-label={`${statsData?.total_datasets || 0} datasets available`}>
                          {mounted && isVisible && (
                            <CountUp
                              start={0}
                              end={statsData?.total_datasets || 0}
                              duration={2.5}
                              separator=","
                              suffix="+"
                            />
                          )}
                        </div>
                        <div className="text-lg font-secondary text-muted">
                          Datasets
                        </div>
                      </motion.div>

                      <motion.div
                        className="text-center"
                        whileHover={{ scale: 1.05, y: -5 }}
                        transition={{ duration: 0.2 }}
                      >
                        <div className="text-4xl lg:text-5xl font-primary font-medium text-gradient-brand mb-2" aria-label={`${statsData?.data_sources || 0} data sources connected`}>
                          {mounted && isVisible && (
                            <CountUp
                              start={0}
                              end={statsData?.data_sources || 0}
                              duration={2}
                              suffix="+"
                            />
                          )}
                        </div>
                        <div className="text-lg font-secondary text-muted">
                          Data Sources
                        </div>
                      </motion.div>

                      <motion.div
                        className="text-center"
                        whileHover={{ scale: 1.05, y: -5 }}
                        transition={{ duration: 0.2 }}
                      >
                        <div className="text-4xl lg:text-5xl font-primary font-medium text-gradient-brand mb-2" aria-label={`${statsData?.countries_covered || 0} countries covered`}>
                          {mounted && isVisible && (
                            <CountUp
                              start={0}
                              end={statsData?.countries_covered || 0}
                              duration={2.2}
                            />
                          )}
                        </div>
                        <div className="text-lg font-secondary text-muted">
                          Countries
                        </div>
                      </motion.div>
                    </div>
                  </section>
                  
                  {/* Show last updated indicator when using cache */}
                  {isUsingCache && lastUpdated && (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className={`text-center mt-4 text-sm ${isStaleData ? 'text-amber-600 dark:text-amber-400' : 'text-gray-500 dark:text-gray-400'}`}
                    >
                      <span className="inline-flex items-center gap-2">
                        {isStaleData ? (
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                                  d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.732-.833-2.5 0L4.232 15.5c-.77.833.192 2.5 1.732 2.5z" />
                          </svg>
                        ) : (
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                                  d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                        )}
                        {isStaleData ? 'Showing cached data (may be outdated)' : 'Last updated'}: {formatLastUpdated()}
                      </span>
                    </motion.div>
                  )}
                </>
              )}
            </motion.div>


            {/* Call-to-action buttons */}
            <motion.div variants={itemVariants} className="flex flex-col sm:flex-row gap-4 justify-center mt-8">
              <motion.button
                onClick={() => navigate('/explore')}
                className="btn-primary text-lg px-8 py-4 group"
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
              >
                Explore Datasets
                <ArrowRightIcon className="ml-2 h-5 w-5 inline transition-transform group-hover:translate-x-1" />
              </motion.button>
              
              <motion.button
                onClick={() => navigate('/docs')}
                className="btn-secondary text-lg px-8 py-4 group"
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
              >
                API Documentation
                <ArrowRightIcon className="ml-2 h-5 w-5 inline transition-transform group-hover:translate-x-1" />
              </motion.button>
            </motion.div>

            {/* Scroll indicator */}
            <motion.div
              variants={itemVariants}
              className="mt-16"
            >
              <motion.div
                animate={{
                  y: [0, 10, 0],
                }}
                transition={{
                  duration: 2,
                  repeat: Infinity,
                  ease: 'easeInOut',
                }}
                className="flex flex-col items-center text-muted"
              >
                <span className="text-sm mb-2 font-secondary">Scroll to explore</span>
                <div className="w-6 h-10 border-2 rounded-full flex justify-center" style={{ borderColor: 'var(--brand-fg-muted)' }}>
                  <motion.div
                    animate={{
                      y: [0, 12, 0],
                    }}
                    transition={{
                      duration: 2,
                      repeat: Infinity,
                      ease: 'easeInOut',
                    }}
                    className="w-1 h-3 rounded-full mt-2"
                    style={{ backgroundColor: 'var(--brand-accent-3)' }}
                  />
                </div>
              </motion.div>
            </motion.div>
          </div>
        </motion.div>
      </div>
    </header>
  );
};

export default HeroSection;
