import React from 'react';
import { motion } from 'framer-motion';

/**
 * Base skeleton component with brand-themed loading animation
 */
const BaseSkeleton = ({ 
  className = '', 
  width = '100%', 
  height = '20px', 
  borderRadius = 'var(--radius-md)',
  animation = 'shimmer-brand'
}) => (
  <div
    className={`${animation} ${className}`}
    style={{
      width,
      height,
      borderRadius,
      backgroundColor: 'var(--brand-bg-elevated)',
    }}
  />
);

/**
 * Text skeleton with multiple line support
 */
export const TextSkeleton = ({ 
  lines = 1, 
  lastLineWidth = '70%',
  className = '',
  spacing = '0.5rem'
}) => (
  <div className={`space-y-2 ${className}`}>
    {Array.from({ length: lines }).map((_, index) => (
      <BaseSkeleton
        key={index}
        height="1rem"
        width={index === lines - 1 && lines > 1 ? lastLineWidth : '100%'}
        className={index > 0 ? `mt-[${spacing}]` : ''}
      />
    ))}
  </div>
);

/**
 * Card skeleton for dataset/content cards
 */
export const CardSkeleton = ({ className = '', showImage = true }) => (
  <motion.div
    className={`card-hover p-6 rounded-xl ${className}`}
    initial={{ opacity: 0, scale: 0.95 }}
    animate={{ opacity: 1, scale: 1 }}
    transition={{ duration: 0.3 }}
  >
    {showImage && (
      <BaseSkeleton
        height="8rem"
        borderRadius="var(--radius-lg)"
        className="mb-4"
      />
    )}
    
    {/* Title */}
    <BaseSkeleton
      height="1.5rem"
      width="85%"
      className="mb-3"
    />
    
    {/* Description */}
    <div className="space-y-2 mb-4">
      <BaseSkeleton height="1rem" />
      <BaseSkeleton height="1rem" />
      <BaseSkeleton height="1rem" width="60%" />
    </div>
    
    {/* Tags */}
    <div className="flex gap-2 mb-4">
      <BaseSkeleton width="4rem" height="1.5rem" borderRadius="var(--radius-sm)" />
      <BaseSkeleton width="3rem" height="1.5rem" borderRadius="var(--radius-sm)" />
      <BaseSkeleton width="5rem" height="1.5rem" borderRadius="var(--radius-sm)" />
    </div>
    
    {/* Footer */}
    <div className="flex justify-between items-center">
      <BaseSkeleton width="6rem" height="1rem" />
      <BaseSkeleton width="5rem" height="2rem" borderRadius="var(--radius-md)" />
    </div>
  </motion.div>
);

/**
 * Table row skeleton
 */
export const TableRowSkeleton = ({ columns = 4, className = '' }) => (
  <motion.tr
    className={className}
    initial={{ opacity: 0, y: 10 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.3 }}
  >
    {Array.from({ length: columns }).map((_, index) => (
      <td key={index} className="p-4">
        <BaseSkeleton
          height="1rem"
          width={index === 0 ? '100%' : `${60 + Math.random() * 30}%`}
        />
      </td>
    ))}
  </motion.tr>
);

/**
 * Search results skeleton
 */
export const SearchResultsSkeleton = ({ count = 6, className = '' }) => (
  <div className={`space-y-6 ${className}`}>
    {Array.from({ length: count }).map((_, index) => (
      <motion.div
        key={index}
        className="card-hover p-6 rounded-xl"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: index * 0.1 }}
      >
        <div className="flex items-start justify-between mb-4">
          <div className="flex-1">
            {/* Title */}
            <BaseSkeleton height="1.5rem" width="80%" className="mb-2" />
            
            {/* Description */}
            <div className="space-y-2 mb-3">
              <BaseSkeleton height="1rem" />
              <BaseSkeleton height="1rem" width="70%" />
            </div>
          </div>
          
          {/* Data type indicator */}
          <BaseSkeleton
            width="0.75rem"
            height="0.75rem"
            borderRadius="50%"
            className="ml-3 mt-1"
          />
        </div>
        
        {/* Metadata */}
        <div className="flex flex-wrap items-center gap-4 text-sm mb-4">
          <BaseSkeleton width="6rem" height="1rem" />
          <BaseSkeleton width="4rem" height="1rem" />
          <BaseSkeleton width="5rem" height="1rem" />
        </div>
        
        {/* Format tags */}
        <div className="flex flex-wrap gap-2 mb-4">
          {Array.from({ length: 3 + Math.floor(Math.random() * 3) }).map((_, tagIndex) => (
            <BaseSkeleton
              key={tagIndex}
              width={`${3 + Math.random() * 2}rem`}
              height="1.5rem"
              borderRadius="var(--radius-sm)"
            />
          ))}
        </div>
        
        {/* Footer */}
        <div className="flex justify-between items-center">
          <div className="flex items-center space-x-4">
            <BaseSkeleton width="5rem" height="1rem" />
            <BaseSkeleton width="4rem" height="1rem" />
          </div>
          <BaseSkeleton width="6rem" height="2.5rem" borderRadius="var(--radius-lg)" />
        </div>
      </motion.div>
    ))}
  </div>
);

/**
 * Feature cards skeleton for homepage
 */
export const FeatureCardsSkeleton = ({ count = 4, className = '' }) => (
  <div className={`grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 ${className}`}>
    {Array.from({ length: count }).map((_, index) => (
      <motion.div
        key={index}
        className="text-center card-hover p-6 rounded-xl"
        initial={{ opacity: 0, y: 20, scale: 0.95 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.5, delay: index * 0.1 }}
      >
        {/* Icon */}
        <BaseSkeleton
          width="4rem"
          height="4rem"
          borderRadius="var(--radius-lg)"
          className="mx-auto mb-4"
        />
        
        {/* Title */}
        <BaseSkeleton height="1.25rem" width="80%" className="mb-2 mx-auto" />
        
        {/* Description */}
        <div className="space-y-2">
          <BaseSkeleton height="1rem" />
          <BaseSkeleton height="1rem" />
          <BaseSkeleton height="1rem" width="60%" className="mx-auto" />
        </div>
      </motion.div>
    ))}
  </div>
);

/**
 * Statistics skeleton
 */
export const StatisticsSkeleton = ({ count = 3, className = '' }) => (
  <div className={`grid grid-cols-1 md:grid-cols-${count} gap-8 ${className}`}>
    {Array.from({ length: count }).map((_, index) => (
      <motion.div
        key={index}
        className="text-center"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: index * 0.1 }}
      >
        {/* Number */}
        <BaseSkeleton height="3rem" width="60%" className="mb-2 mx-auto" />
        
        {/* Label */}
        <BaseSkeleton height="1.25rem" width="50%" className="mx-auto" />
      </motion.div>
    ))}
  </div>
);

/**
 * Navigation skeleton
 */
export const NavigationSkeleton = ({ className = '' }) => (
  <motion.div
    className={`flex items-center justify-between p-6 ${className}`}
    initial={{ opacity: 0 }}
    animate={{ opacity: 1 }}
    transition={{ duration: 0.3 }}
  >
    {/* Logo */}
    <BaseSkeleton width="8rem" height="2rem" />
    
    {/* Navigation items */}
    <div className="hidden md:flex space-x-8">
      {Array.from({ length: 4 }).map((_, index) => (
        <BaseSkeleton key={index} width="4rem" height="1.5rem" />
      ))}
    </div>
    
    {/* Action button */}
    <BaseSkeleton width="6rem" height="2.5rem" borderRadius="var(--radius-lg)" />
  </motion.div>
);

/**
 * Map skeleton
 */
export const MapSkeleton = ({ height = '400px', className = '' }) => (
  <motion.div
    className={`relative overflow-hidden rounded-xl ${className}`}
    style={{ height }}
    initial={{ opacity: 0, scale: 0.98 }}
    animate={{ opacity: 1, scale: 1 }}
    transition={{ duration: 0.5 }}
  >
    <BaseSkeleton
      width="100%"
      height="100%"
      borderRadius="var(--radius-xl)"
      animation="animate-shimmer-brand"
    />
    
    {/* Overlay controls */}
    <div className="absolute top-4 left-4 space-y-2">
      <BaseSkeleton width="2.5rem" height="2.5rem" borderRadius="var(--radius-md)" />
      <BaseSkeleton width="2.5rem" height="2.5rem" borderRadius="var(--radius-md)" />
    </div>
    
    <div className="absolute top-4 right-4">
      <BaseSkeleton width="8rem" height="2rem" borderRadius="var(--radius-md)" />
    </div>
    
    {/* Legend */}
    <div className="absolute bottom-4 left-4">
      <BaseSkeleton width="6rem" height="4rem" borderRadius="var(--radius-md)" />
    </div>
  </motion.div>
);

/**
 * Form skeleton
 */
export const FormSkeleton = ({ fields = 4, className = '' }) => (
  <motion.div
    className={`space-y-6 ${className}`}
    initial={{ opacity: 0, y: 20 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.4 }}
  >
    {Array.from({ length: fields }).map((_, index) => (
      <div key={index} className="space-y-2">
        {/* Label */}
        <BaseSkeleton width="6rem" height="1rem" />
        
        {/* Input field */}
        <BaseSkeleton height="2.5rem" borderRadius="var(--radius-md)" />
      </div>
    ))}
    
    {/* Submit button */}
    <BaseSkeleton width="8rem" height="2.5rem" borderRadius="var(--radius-lg)" />
  </motion.div>
);

/**
 * List skeleton
 */
export const ListSkeleton = ({ items = 5, showAvatar = false, className = '' }) => (
  <div className={`space-y-4 ${className}`}>
    {Array.from({ length: items }).map((_, index) => (
      <motion.div
        key={index}
        className="flex items-center space-x-4 p-4 rounded-lg"
        style={{ backgroundColor: 'var(--brand-bg-elevated)' }}
        initial={{ opacity: 0, x: -20 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.3, delay: index * 0.05 }}
      >
        {showAvatar && (
          <BaseSkeleton width="3rem" height="3rem" borderRadius="50%" />
        )}
        
        <div className="flex-1 space-y-2">
          <BaseSkeleton height="1.25rem" width="70%" />
          <BaseSkeleton height="1rem" width="50%" />
        </div>
        
        <BaseSkeleton width="4rem" height="1.5rem" borderRadius="var(--radius-sm)" />
      </motion.div>
    ))}
  </div>
);

/**
 * Page skeleton wrapper
 */
export const PageSkeleton = ({ children, className = '' }) => (
  <motion.div
    className={`min-h-screen ${className}`}
    style={{ backgroundColor: 'var(--brand-bg)' }}
    initial={{ opacity: 0 }}
    animate={{ opacity: 1 }}
    transition={{ duration: 0.3 }}
  >
    {children}
  </motion.div>
);

/**
 * Loading spinner with brand styling
 */
export const BrandSpinner = ({ size = '2rem', className = '' }) => (
  <motion.div
    className={`inline-block ${className}`}
    style={{ width: size, height: size }}
    animate={{ rotate: 360 }}
    transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
  >
    <div
      className="w-full h-full border-2 border-t-transparent rounded-full"
      style={{ borderColor: 'var(--brand-accent-3)' }}
    />
  </motion.div>
);

/**
 * Pulsing dots loader
 */
export const PulsingDots = ({ className = '' }) => (
  <div className={`flex space-x-2 ${className}`}>
    {Array.from({ length: 3 }).map((_, index) => (
      <motion.div
        key={index}
        className="w-3 h-3 rounded-full"
        style={{ backgroundColor: 'var(--brand-accent-1)' }}
        animate={{
          scale: [1, 1.2, 1],
          opacity: [0.7, 1, 0.7],
        }}
        transition={{
          duration: 0.6,
          repeat: Infinity,
          delay: index * 0.2,
        }}
      />
    ))}
  </div>
);

const Skeleton = {
  BaseSkeleton,
  TextSkeleton,
  CardSkeleton,
  TableRowSkeleton,
  SearchResultsSkeleton,
  FeatureCardsSkeleton,
  StatisticsSkeleton,
  NavigationSkeleton,
  MapSkeleton,
  FormSkeleton,
  ListSkeleton,
  PageSkeleton,
  BrandSpinner,
  PulsingDots
};

export default Skeleton;
