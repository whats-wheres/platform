import { useState, useEffect, useRef } from 'react';

/**
 * Custom hook for scroll-triggered animations
 * @param {Object} options - Configuration options
 * @param {number} options.threshold - Intersection threshold (0-1)
 * @param {string} options.rootMargin - Root margin for intersection observer
 * @param {boolean} options.triggerOnce - Whether to trigger animation only once
 * @param {number} options.delay - Animation delay in milliseconds
 * @returns {Object} - Reference and animation state
 */
export const useScrollAnimation = (options = {}) => {
  const {
    threshold = 0.1,
    rootMargin = '0px 0px -50px 0px',
    triggerOnce = true,
    delay = 0
  } = options;

  const [isVisible, setIsVisible] = useState(false);
  const [hasTriggered, setHasTriggered] = useState(false);
  const elementRef = useRef(null);

  useEffect(() => {
    const element = elementRef.current;
    if (!element) return;

    // Check if user prefers reduced motion
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReducedMotion) {
      setIsVisible(true);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && (!triggerOnce || !hasTriggered)) {
            if (delay > 0) {
              setTimeout(() => {
                setIsVisible(true);
                setHasTriggered(true);
              }, delay);
            } else {
              setIsVisible(true);
              setHasTriggered(true);
            }
          } else if (!triggerOnce) {
            setIsVisible(entry.isIntersecting);
          }
        });
      },
      {
        threshold,
        rootMargin
      }
    );

    observer.observe(element);

    return () => {
      observer.unobserve(element);
    };
  }, [threshold, rootMargin, triggerOnce, delay, hasTriggered]);

  return { ref: elementRef, isVisible };
};

/**
 * Custom hook for staggered animations
 * @param {number} count - Number of items to animate
 * @param {number} staggerDelay - Delay between each item (ms)
 * @param {Object} options - Additional options for scroll animation
 * @returns {Array} - Array of animation states
 */
export const useStaggeredAnimation = (count, staggerDelay = 100, options = {}) => {
  const [animationStates, setAnimationStates] = useState(
    Array(count).fill(false)
  );
  const { ref, isVisible } = useScrollAnimation(options);

  useEffect(() => {
    if (isVisible && !animationStates.some(Boolean)) {
      // Check if user prefers reduced motion
      const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      
      if (prefersReducedMotion) {
        // Show all items immediately if user prefers reduced motion
        setAnimationStates(Array(count).fill(true));
      } else {
        // Stagger the animations
        for (let i = 0; i < count; i++) {
          setTimeout(() => {
            setAnimationStates(prev => {
              const newState = [...prev];
              newState[i] = true;
              return newState;
            });
          }, i * staggerDelay);
        }
      }
    }
  }, [isVisible, count, staggerDelay, animationStates]);

  return { ref, animationStates };
};

/**
 * Custom hook for parallax scrolling effect
 * @param {number} speed - Parallax speed (0-1, where 0.5 is half speed)
 * @returns {Object} - Reference and transform value
 */
export const useParallax = (speed = 0.5) => {
  const [transform, setTransform] = useState('translateY(0px)');
  const elementRef = useRef(null);

  useEffect(() => {
    // Check if user prefers reduced motion
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReducedMotion) return;

    const handleScroll = () => {
      const element = elementRef.current;
      if (!element) return;

      const rect = element.getBoundingClientRect();
      const scrolled = window.pageYOffset;
      const parallaxValue = scrolled * speed;
      
      setTransform(`translateY(${parallaxValue}px)`);
    };

    // Throttle scroll events for performance
    let ticking = false;
    const throttledHandleScroll = () => {
      if (!ticking) {
        requestAnimationFrame(() => {
          handleScroll();
          ticking = false;
        });
        ticking = true;
      }
    };

    window.addEventListener('scroll', throttledHandleScroll);
    return () => window.removeEventListener('scroll', throttledHandleScroll);
  }, [speed]);

  return { ref: elementRef, transform };
};

/**
 * Custom hook for scroll progress tracking
 * @returns {number} - Scroll progress (0-1)
 */
export const useScrollProgress = () => {
  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    const handleScroll = () => {
      const scrolled = window.pageYOffset;
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      const progress = Math.min(scrolled / maxScroll, 1);
      setScrollProgress(progress);
    };

    // Throttle scroll events for performance
    let ticking = false;
    const throttledHandleScroll = () => {
      if (!ticking) {
        requestAnimationFrame(() => {
          handleScroll();
          ticking = false;
        });
        ticking = true;
      }
    };

    window.addEventListener('scroll', throttledHandleScroll);
    handleScroll(); // Initial call
    
    return () => window.removeEventListener('scroll', throttledHandleScroll);
  }, []);

  return scrollProgress;
};

/**
 * Custom hook for counting animation
 * @param {number} end - End value for counter
 * @param {number} duration - Animation duration in milliseconds
 * @param {boolean} shouldStart - Whether to start the animation
 * @returns {number} - Current counter value
 */
export const useCountAnimation = (end, duration = 2000, shouldStart = false) => {
  const [count, setCount] = useState(0);
  const [hasStarted, setHasStarted] = useState(false);

  useEffect(() => {
    if (shouldStart && !hasStarted) {
      setHasStarted(true);
      
      // Check if user prefers reduced motion
      const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      
      if (prefersReducedMotion) {
        setCount(end);
        return;
      }

      const startTime = Date.now();
      const startValue = 0;

      const animate = () => {
        const elapsed = Date.now() - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // Use easing function for smooth animation
        const easeOutQuart = 1 - Math.pow(1 - progress, 4);
        const currentCount = Math.floor(startValue + (end - startValue) * easeOutQuart);
        
        setCount(currentCount);

        if (progress < 1) {
          requestAnimationFrame(animate);
        }
      };

      requestAnimationFrame(animate);
    }
  }, [end, duration, shouldStart, hasStarted]);

  return count;
};

/**
 * Custom hook for typing animation
 * @param {string} text - Text to animate
 * @param {number} speed - Typing speed in milliseconds per character
 * @param {boolean} shouldStart - Whether to start the animation
 * @returns {string} - Current displayed text
 */
export const useTypewriter = (text, speed = 100, shouldStart = false) => {
  const [displayText, setDisplayText] = useState('');
  const [currentIndex, setCurrentIndex] = useState(0);

  useEffect(() => {
    if (!shouldStart) return;

    // Check if user prefers reduced motion
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    
    if (prefersReducedMotion) {
      setDisplayText(text);
      return;
    }

    if (currentIndex < text.length) {
      const timeout = setTimeout(() => {
        setDisplayText(prev => prev + text[currentIndex]);
        setCurrentIndex(prev => prev + 1);
      }, speed);

      return () => clearTimeout(timeout);
    }
  }, [text, speed, shouldStart, currentIndex]);

  useEffect(() => {
    // Reset when text changes
    setDisplayText('');
    setCurrentIndex(0);
  }, [text]);

  return displayText;
};

export default useScrollAnimation;