import { useState, useEffect, useRef, useCallback } from 'react';

/**
 * Custom hook for Intersection Observer API
 * @param {Object} options - Intersection Observer options
 * @param {number|number[]} options.threshold - Visibility threshold(s)
 * @param {string} options.rootMargin - Root margin for intersection area
 * @param {Element} options.root - Root element for intersection
 * @param {boolean} options.triggerOnce - Whether to trigger only once
 * @param {boolean} options.initialIsIntersecting - Initial intersection state
 * @returns {Object} - Reference, intersection state, and entry
 */
export const useIntersectionObserver = (options = {}) => {
  const {
    threshold = 0.1,
    rootMargin = '0px',
    root = null,
    triggerOnce = false,
    initialIsIntersecting = false,
  } = options;

  const [entry, setEntry] = useState(null);
  const [isIntersecting, setIsIntersecting] = useState(initialIsIntersecting);
  const [hasIntersected, setHasIntersected] = useState(false);
  const targetRef = useRef(null);

  const updateEntry = useCallback((entries) => {
    const [entry] = entries;
    setEntry(entry);
    
    const isCurrentlyIntersecting = entry.isIntersecting;
    setIsIntersecting(isCurrentlyIntersecting);

    if (isCurrentlyIntersecting && !hasIntersected) {
      setHasIntersected(true);
    }
  }, [hasIntersected]);

  useEffect(() => {
    const target = targetRef.current;
    if (!target) return;

    // Check if user prefers reduced motion - if so, trigger immediately
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReducedMotion) {
      setIsIntersecting(true);
      setHasIntersected(true);
      return;
    }

    // Create intersection observer
    const observer = new IntersectionObserver(updateEntry, {
      threshold,
      rootMargin,
      root
    });

    observer.observe(target);

    return () => {
      observer.unobserve(target);
    };
  }, [threshold, rootMargin, root, updateEntry]);

  // If triggerOnce is true and we've intersected, always return true
  const finalIsIntersecting = triggerOnce && hasIntersected ? true : isIntersecting;

  return {
    ref: targetRef,
    isIntersecting: finalIsIntersecting,
    hasIntersected,
    entry
  };
};

/**
 * Hook for observing multiple elements
 * @param {Object} options - Intersection Observer options
 * @returns {Object} - Add/remove functions and intersection map
 */
export const useMultipleIntersectionObserver = (options = {}) => {
  const {
    threshold = 0.1,
    rootMargin = '0px',
    root = null,
  } = options;

  const [intersections, setIntersections] = useState(new Map());
  const observerRef = useRef(null);
  const elementsRef = useRef(new Set());

  const updateIntersections = useCallback((entries) => {
    setIntersections(prev => {
      const newMap = new Map(prev);
      entries.forEach(entry => {
        const id = entry.target.dataset.observerId;
        newMap.set(id, {
          isIntersecting: entry.isIntersecting,
          entry
        });
      });
      return newMap;
    });
  }, []);

  useEffect(() => {
    // Check if user prefers reduced motion
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    
    if (!prefersReducedMotion) {
      observerRef.current = new IntersectionObserver(updateIntersections, {
        threshold,
        rootMargin,
        root
      });
    }

    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
      }
    };
  }, [threshold, rootMargin, root, updateIntersections]);

  const addElement = useCallback((element, id) => {
    if (!element || !id) return;

    // Check if user prefers reduced motion
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    
    if (prefersReducedMotion) {
      setIntersections(prev => new Map(prev).set(id, {
        isIntersecting: true,
        entry: null
      }));
      return;
    }

    element.dataset.observerId = id;
    elementsRef.current.add(element);
    
    if (observerRef.current) {
      observerRef.current.observe(element);
    }
  }, []);

  const removeElement = useCallback((element, id) => {
    if (!element || !id) return;

    elementsRef.current.delete(element);
    setIntersections(prev => {
      const newMap = new Map(prev);
      newMap.delete(id);
      return newMap;
    });

    if (observerRef.current) {
      observerRef.current.unobserve(element);
    }
  }, []);

  return {
    intersections,
    addElement,
    removeElement
  };
};

/**
 * Hook for lazy loading with intersection observer
 * @param {Object} options - Configuration options
 * @returns {Object} - Reference and loading state
 */
export const useLazyLoading = (options = {}) => {
  const {
    threshold = 0.1,
    rootMargin = '50px',
    triggerOnce = true
  } = options;

  const [shouldLoad, setShouldLoad] = useState(false);
  const [isLoaded, setIsLoaded] = useState(false);
  const { ref, isIntersecting } = useIntersectionObserver({
    threshold,
    rootMargin,
    triggerOnce
  });

  useEffect(() => {
    if (isIntersecting && !shouldLoad) {
      setShouldLoad(true);
    }
  }, [isIntersecting, shouldLoad]);

  const markAsLoaded = useCallback(() => {
    setIsLoaded(true);
  }, []);

  return {
    ref,
    shouldLoad,
    isLoaded,
    markAsLoaded
  };
};

/**
 * Hook for progress tracking based on scroll position
 * @param {Object} options - Configuration options
 * @returns {Object} - Reference and progress value
 */
export const useScrollProgress = (options = {}) => {
  const {
    threshold = 0,
    rootMargin = '0px'
  } = options;

  const [progress, setProgress] = useState(0);
  const { ref, entry } = useIntersectionObserver({
    threshold,
    rootMargin,
    triggerOnce: false
  });

  useEffect(() => {
    const handleScroll = () => {
      if (!entry || !entry.target) return;

      const element = entry.target;
      const rect = element.getBoundingClientRect();
      const windowHeight = window.innerHeight;
      
      // Calculate progress based on element position
      let progressValue = 0;
      
      if (rect.top <= windowHeight && rect.bottom >= 0) {
        const elementHeight = rect.height;
        const visibleHeight = Math.min(rect.bottom, windowHeight) - Math.max(rect.top, 0);
        progressValue = visibleHeight / elementHeight;
      } else if (rect.top > windowHeight) {
        progressValue = 0;
      } else if (rect.bottom < 0) {
        progressValue = 1;
      }

      setProgress(Math.max(0, Math.min(1, progressValue)));
    };

    if (entry) {
      handleScroll(); // Initial calculation
      
      // Throttle scroll events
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
    }
  }, [entry]);

  return { ref, progress };
};

/**
 * Hook for visibility tracking with custom callbacks
 * @param {Object} callbacks - Callback functions
 * @param {Function} callbacks.onEnter - Called when element enters viewport
 * @param {Function} callbacks.onLeave - Called when element leaves viewport
 * @param {Object} options - Intersection observer options
 * @returns {Object} - Reference and visibility state
 */
export const useVisibilityTracker = (callbacks = {}, options = {}) => {
  const { onEnter, onLeave } = callbacks;
  const [isVisible, setIsVisible] = useState(false);
  const { ref, isIntersecting } = useIntersectionObserver({
    ...options,
    triggerOnce: false
  });

  useEffect(() => {
    if (isIntersecting && !isVisible) {
      setIsVisible(true);
      if (onEnter) onEnter();
    } else if (!isIntersecting && isVisible) {
      setIsVisible(false);
      if (onLeave) onLeave();
    }
  }, [isIntersecting, isVisible, onEnter, onLeave]);

  return { ref, isVisible };
};

/**
 * Hook for infinite scrolling
 * @param {Function} loadMore - Function to load more items
 * @param {Object} options - Configuration options
 * @returns {Object} - Reference for sentinel element
 */
export const useInfiniteScroll = (loadMore, options = {}) => {
  const {
    threshold = 1.0,
    rootMargin = '100px',
    hasMore = true,
    isLoading = false
  } = options;

  const { ref, isIntersecting } = useIntersectionObserver({
    threshold,
    rootMargin,
    triggerOnce: false
  });

  useEffect(() => {
    if (isIntersecting && hasMore && !isLoading && loadMore) {
      loadMore();
    }
  }, [isIntersecting, hasMore, isLoading, loadMore]);

  return { ref };
};

/**
 * Hook for animating elements on scroll with custom transitions
 * @param {Object} animations - Animation configurations
 * @param {Object} options - Intersection observer options
 * @returns {Object} - Reference and animation trigger state
 */
export const useScrollAnimations = (animations = {}, options = {}) => {
  const [activeAnimations, setActiveAnimations] = useState(new Set());
  const { ref, isIntersecting, hasIntersected } = useIntersectionObserver({
    triggerOnce: true,
    ...options
  });

  useEffect(() => {
    if (isIntersecting || hasIntersected) {
      // Check if user prefers reduced motion
      const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      
      if (prefersReducedMotion) {
        // Skip animations and set final states
        setActiveAnimations(new Set(Object.keys(animations)));
        return;
      }

      // Trigger animations with delays
      Object.entries(animations).forEach(([key, config]) => {
        const delay = config.delay || 0;
        setTimeout(() => {
          setActiveAnimations(prev => new Set(prev).add(key));
        }, delay);
      });
    }
  }, [isIntersecting, hasIntersected, animations]);

  return {
    ref,
    activeAnimations,
    isTriggered: isIntersecting || hasIntersected
  };
};

export default useIntersectionObserver;