import React from 'react';
import { motion } from 'framer-motion';

const SkeletonStats = () => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-8 max-w-4xl mx-auto">
      {[1, 2, 3].map((index) => (
        <motion.div
          key={index}
          className="text-center"
          animate={{ opacity: [0.5, 1, 0.5] }}
          transition={{ 
            duration: 1.5, 
            repeat: Infinity,
            delay: index * 0.2 // Stagger the animation
          }}
        >
          {/* Number placeholder */}
          <div 
            className="h-12 lg:h-14 bg-gray-300 dark:bg-gray-700 rounded-lg mb-2 animate-pulse"
            style={{ 
              backgroundColor: 'rgba(139, 92, 246, 0.1)', // Brand purple with low opacity
              width: '120px',
              margin: '0 auto'
            }}
          />
          {/* Label placeholder */}
          <div 
            className="h-6 bg-gray-300 dark:bg-gray-700 rounded w-24 mx-auto animate-pulse"
            style={{ 
              backgroundColor: 'rgba(139, 92, 246, 0.05)' // Even lighter brand color
            }}
          />
        </motion.div>
      ))}
    </div>
  );
};

export default SkeletonStats;