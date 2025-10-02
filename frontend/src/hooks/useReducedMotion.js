import { useState, useEffect } from 'react';

/**
 * Hook to detect user's motion preferences
 * Returns true if user prefers reduced motion
 */
export const useReducedMotion = () => {
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);

  useEffect(() => {
    // Check if window and matchMedia are available (client-side only)
    if (typeof window === 'undefined' || !window.matchMedia) {
      return;
    }

    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    
    // Set initial value
    setPrefersReducedMotion(mediaQuery.matches);

    // Listen for changes
    const handleChange = (event) => {
      setPrefersReducedMotion(event.matches);
    };

    mediaQuery.addEventListener('change', handleChange);

    return () => {
      mediaQuery.removeEventListener('change', handleChange);
    };
  }, []);

  return prefersReducedMotion;
};

/**
 * Hook that returns safe animation props based on user preferences
 * @param {Object} animationProps - Default animation properties
 * @param {Object} reducedProps - Properties to use when motion is reduced
 * @returns {Object} - Safe animation properties
 */
export const useSafeAnimation = (animationProps = {}, reducedProps = {}) => {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion) {
    const { animate: reducedAnimate, initial: reducedInitial, transition: reducedTransition, ...otherReducedProps } = reducedProps;

    return {
      ...animationProps,
      ...otherReducedProps,
      transition: { duration: 0.01, ...reducedTransition },
      // Remove most animations but keep opacity changes for UX
      initial: reducedInitial || { opacity: 0 },
      animate: reducedAnimate || { opacity: 1 }
    };
  }

  return animationProps;
};

/**
 * Hook for creating motion-safe variants for Framer Motion
 * @param {Object} variants - Animation variants
 * @returns {Object} - Motion-safe variants
 */
export const useMotionSafeVariants = (variants) => {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion) {
    // Create reduced motion versions of variants
    const reducedVariants = {};
    
    Object.keys(variants).forEach(key => {
      const variant = variants[key];
      
      if (typeof variant === 'object') {
        reducedVariants[key] = {
          ...variant,
          // Remove transform animations but keep opacity
          x: variant.opacity !== undefined ? 0 : variant.x,
          y: variant.opacity !== undefined ? 0 : variant.y,
          scale: variant.opacity !== undefined ? 1 : variant.scale,
          rotate: variant.opacity !== undefined ? 0 : variant.rotate,
          // Keep opacity changes as they're important for UX
          opacity: variant.opacity,
          // Reduce transition duration
          transition: {
            duration: 0.01,
            ...variant.transition
          }
        };
      } else {
        reducedVariants[key] = variant;
      }
    });
    
    return reducedVariants;
  }

  return variants;
};

/**
 * Hook for creating accessible transitions
 * @param {Object} defaultTransition - Default transition properties
 * @returns {Object} - Accessible transition properties
 */
export const useAccessibleTransition = (defaultTransition = {}) => {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion) {
    return {
      duration: 0.01,
      ease: 'linear'
    };
  }

  return {
    duration: 0.3,
    ease: [0.4, 0, 0.2, 1], // Default smooth easing
    ...defaultTransition
  };
};

/**
 * Hook for creating motion-safe spring animations
 * @param {Object} springConfig - Spring animation configuration
 * @returns {Object} - Motion-safe spring configuration
 */
export const useMotionSafeSpring = (springConfig = {}) => {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion) {
    return {
      type: 'tween',
      duration: 0.01,
      ease: 'linear'
    };
  }

  return {
    type: 'spring',
    stiffness: 100,
    damping: 10,
    ...springConfig
  };
};

/**
 * Hook for conditional animation rendering
 * @param {Function} animatedComponent - Component with animations
 * @param {Function} staticComponent - Static component fallback
 * @returns {Function} - Component to render based on motion preference
 */
export const useConditionalAnimation = (animatedComponent, staticComponent) => {
  const prefersReducedMotion = useReducedMotion();

  return prefersReducedMotion ? staticComponent : animatedComponent;
};

/**
 * Hook for auto-play control based on accessibility preferences
 * @param {boolean} defaultAutoPlay - Default auto-play state
 * @returns {boolean} - Whether auto-play should be enabled
 */
export const useAccessibleAutoPlay = (defaultAutoPlay = true) => {
  const prefersReducedMotion = useReducedMotion();

  // Disable auto-play if user prefers reduced motion
  return prefersReducedMotion ? false : defaultAutoPlay;
};

/**
 * Hook for creating scroll-based animations that respect motion preferences
 * @param {Object} scrollAnimation - Scroll animation configuration
 * @returns {Object} - Motion-safe scroll animation
 */
export const useMotionSafeScroll = (scrollAnimation = {}) => {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion) {
    return {
      ...scrollAnimation,
      // Keep scroll-triggered visibility changes but remove transforms
      animate: scrollAnimation.animate ? {
        opacity: scrollAnimation.animate.opacity || 1,
        x: 0,
        y: 0,
        scale: 1,
        rotate: 0
      } : { opacity: 1 },
      transition: { duration: 0.01 }
    };
  }

  return scrollAnimation;
};

/**
 * Debug hook to show motion preference in development
 * @returns {string} - Motion preference status
 */
export const useMotionPreferenceDebug = () => {
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (process.env.NODE_ENV === 'development') {
      console.log(`Motion preference: ${prefersReducedMotion ? 'Reduced' : 'No preference'}`);
    }
  }, [prefersReducedMotion]);

  return prefersReducedMotion ? 'reduced' : 'no-preference';
};

export default useReducedMotion;