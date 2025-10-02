import React from 'react';
import { motion } from 'framer-motion';
import { useStaggeredAnimation } from '../hooks/useScrollAnimation';

const FeaturesGrid = ({ features }) => {
  const { ref: featuresRef, animationStates } = useStaggeredAnimation(features.length, 200, {
    threshold: 0.2,
    triggerOnce: true
  });

  return (
    <div ref={featuresRef} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
      {features.map((feature, index) => {
        const IconComponent = feature.icon;
        const isVisible = animationStates[index];
        return (
          <motion.div 
            key={index} 
            className="text-center group card-hover p-6 rounded-xl"
            initial={{ opacity: 0, y: 30, scale: 0.95 }}
            animate={isVisible ? { opacity: 1, y: 0, scale: 1 } : { opacity: 0, y: 30, scale: 0.95 }}
            transition={{ duration: 0.5, delay: index * 0.1 }}
            whileHover={{ y: -5, transition: { duration: 0.2 } }}
          >
            <motion.div 
              className="mx-auto w-16 h-16 rounded-lg flex items-center justify-center mb-4 bg-gradient-brand"
              whileHover={{ scale: 1.1, rotate: 5 }}
              transition={{ duration: 0.2 }}
            >
              <IconComponent className="h-8 w-8 text-white" />
            </motion.div>
            <h3 className="heading-5 mb-2">{feature.title}</h3>
            <p className="text-muted font-secondary">{feature.description}</p>
          </motion.div>
        );
      })}
    </div>
  );
};

export default FeaturesGrid;