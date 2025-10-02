/**
 * Development Logger - Browser Console Interceptor
 * 
 * This utility intercepts browser console calls and forwards them to the
 * unified development logging server for aggregated display.
 * 
 * Features:
 * - Intercepts console.log, console.error, console.warn, console.info
 * - Captures network requests via fetch/XMLHttpRequest
 * - Includes component stack traces
 * - Adds performance timing information
 * - Only active in development environment
 */

// Only initialize in development mode
if (process.env.NODE_ENV === 'development' && process.env.REACT_APP_UNIFIED_LOGGING === 'true') {
  
  let logEndpoint = 'http://localhost:3001/browser-log';
  let networkEndpoint = 'http://localhost:3001/browser-network';
  
  // Store original console methods
  const originalConsole = {
    log: console.log,
    error: console.error,
    warn: console.warn,
    info: console.info,
    debug: console.debug
  };

  // Queue for batching logs to reduce network overhead
  let logQueue = [];
  let flushTimeout = null;
  const BATCH_SIZE = 10;
  const FLUSH_INTERVAL = 100; // ms

  /**
   * Get current component name from React stack trace
   */
  function getCurrentComponent() {
    const stack = new Error().stack;
    if (!stack) return null;

    // Look for React component patterns in stack trace
    const componentMatch = stack.match(/at\s+(\w+)\s+\(/);
    if (componentMatch && componentMatch[1] !== 'Object') {
      return componentMatch[1];
    }

    // Try to find component in file paths
    const fileMatch = stack.match(/\/([A-Z][a-zA-Z]+)\.js/);
    return fileMatch ? fileMatch[1] : null;
  }

  /**
   * Get current page URL without query params for cleaner logs
   */
  function getCurrentPage() {
    return window.location.pathname;
  }

  /**
   * Send log batch to development server
   */
  function flushLogs() {
    if (logQueue.length === 0) return;

    const logsToSend = [...logQueue];
    logQueue = [];

    // Send asynchronously without blocking the app
    fetch(logEndpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        logs: logsToSend,
        timestamp: Date.now(),
        url: getCurrentPage()
      })
    }).catch(() => {
      // Silently fail if dev server isn't available
      // Don't log this error to avoid infinite loops
    });

    flushTimeout = null;
  }

  /**
   * Add log to queue and schedule flush
   */
  function queueLog(type, args, component) {
    const logEntry = {
      type,
      message: formatLogArgs(args),
      timestamp: Date.now(),
      component,
      url: getCurrentPage(),
      userAgent: navigator.userAgent.split(' ')[0] // Just browser name
    };

    logQueue.push(logEntry);

    // Flush immediately for errors, or when batch is full
    if (type === 'error' || logQueue.length >= BATCH_SIZE) {
      if (flushTimeout) {
        clearTimeout(flushTimeout);
      }
      flushLogs();
    } else if (!flushTimeout) {
      flushTimeout = setTimeout(flushLogs, FLUSH_INTERVAL);
    }
  }

  /**
   * Format console arguments into a readable string
   */
  function formatLogArgs(args) {
    return Array.from(args).map(arg => {
      if (typeof arg === 'object') {
        try {
          // Special handling for common object types
          if (arg instanceof Error) {
            return `Error: ${arg.message}\n${arg.stack}`;
          }
          if (arg instanceof Event) {
            return `Event: ${arg.type} on ${arg.target?.tagName}`;
          }
          if (arg && arg.constructor && arg.constructor.name === 'SyntheticEvent') {
            return `React Event: ${arg.type}`;
          }
          
          // Limit object serialization depth to prevent large payloads
          return JSON.stringify(arg, null, 2).substring(0, 1000);
        } catch (e) {
          return '[Object - could not serialize]';
        }
      }
      return String(arg);
    }).join(' ');
  }

  /**
   * Enhanced console interceptors
   */
  function createConsoleInterceptor(type, originalMethod) {
    return function(...args) {
      // Call original method first
      originalMethod.apply(console, args);

      // Send to unified logger
      const component = getCurrentComponent();
      queueLog(type, args, component);
    };
  }

  // Replace console methods
  console.log = createConsoleInterceptor('log', originalConsole.log);
  console.error = createConsoleInterceptor('error', originalConsole.error);
  console.warn = createConsoleInterceptor('warn', originalConsole.warn);
  console.info = createConsoleInterceptor('info', originalConsole.info);
  console.debug = createConsoleInterceptor('debug', originalConsole.debug);

  /**
   * Network request interceptor for fetch API
   */
  const originalFetch = window.fetch;
  window.fetch = function(...args) {
    const startTime = performance.now();
    const [url, options = {}] = args;
    const method = options.method || 'GET';

    return originalFetch.apply(this, args)
      .then(response => {
        const endTime = performance.now();
        const responseTime = Math.round(endTime - startTime);

        // Send network log
        fetch(networkEndpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            method,
            url: typeof url === 'string' ? url : url.toString(),
            status: response.status,
            responseTime,
            timestamp: Date.now(),
            component: getCurrentComponent(),
            page: getCurrentPage()
          })
        }).catch(() => {
          // Silently fail
        });

        return response;
      })
      .catch(error => {
        const endTime = performance.now();
        const responseTime = Math.round(endTime - startTime);

        // Send error log
        fetch(networkEndpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            method,
            url: typeof url === 'string' ? url : url.toString(),
            status: 0,
            error: error.message,
            responseTime,
            timestamp: Date.now(),
            component: getCurrentComponent(),
            page: getCurrentPage()
          })
        }).catch(() => {
          // Silently fail
        });

        throw error;
      });
  };

  /**
   * XMLHttpRequest interceptor for older Ajax calls
   */
  const originalXHROpen = XMLHttpRequest.prototype.open;
  const originalXHRSend = XMLHttpRequest.prototype.send;

  XMLHttpRequest.prototype.open = function(method, url, ...args) {
    this._method = method;
    this._url = url;
    this._startTime = performance.now();
    return originalXHROpen.apply(this, [method, url, ...args]);
  };

  XMLHttpRequest.prototype.send = function(...args) {
    const xhr = this;
    const originalOnLoad = xhr.onload;
    const originalOnError = xhr.onerror;

    xhr.onload = function(event) {
      const responseTime = Math.round(performance.now() - xhr._startTime);
      
      fetch(networkEndpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          method: xhr._method,
          url: xhr._url,
          status: xhr.status,
          responseTime,
          timestamp: Date.now(),
          component: getCurrentComponent(),
          page: getCurrentPage()
        })
      }).catch(() => {});

      if (originalOnLoad) {
        originalOnLoad.apply(xhr, [event]);
      }
    };

    xhr.onerror = function(event) {
      const responseTime = Math.round(performance.now() - xhr._startTime);
      
      fetch(networkEndpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          method: xhr._method,
          url: xhr._url,
          status: 0,
          error: 'Network Error',
          responseTime,
          timestamp: Date.now(),
          component: getCurrentComponent(),
          page: getCurrentPage()
        })
      }).catch(() => {});

      if (originalOnError) {
        originalOnError.apply(xhr, [event]);
      }
    };

    return originalXHRSend.apply(this, args);
  };

  /**
   * React Error Boundary integration
   */
  window.addEventListener('error', (event) => {
    console.error('Global Error:', event.error);
  });

  window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled Promise Rejection:', event.reason);
  });

  /**
   * Performance monitoring
   */
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      if (entry.entryType === 'navigation') {
        console.info(`Page Load: ${Math.round(entry.loadEventEnd - entry.loadEventStart)}ms`);
      } else if (entry.entryType === 'largest-contentful-paint') {
        console.info(`LCP: ${Math.round(entry.startTime)}ms`);
      } else if (entry.entryType === 'first-input') {
        console.info(`FID: ${Math.round(entry.processingStart - entry.startTime)}ms`);
      }
    }
  });

  // Observe performance metrics
  try {
    observer.observe({ entryTypes: ['navigation', 'largest-contentful-paint', 'first-input'] });
  } catch (e) {
    // Some browsers don't support all entry types
  }

  /**
   * Development helpers
   */
  window.devLogger = {
    /**
     * Send a custom log message
     */
    log: (message, type = 'info', data = null) => {
      queueLog(type, [message, data].filter(Boolean), getCurrentComponent());
    },

    /**
     * Get current logging stats
     */
    getStats: () => ({
      queueLength: logQueue.length,
      component: getCurrentComponent(),
      page: getCurrentPage()
    }),

    /**
     * Manually flush log queue
     */
    flush: () => {
      flushLogs();
    },

    /**
     * Restore original console (for debugging)
     */
    restore: () => {
      Object.assign(console, originalConsole);
    }
  };

  // Initial connection test
  console.info('🔌 Unified logging initialized - browser console connected');
  
} else {
  // In production or when unified logging is disabled, provide no-op
  window.devLogger = {
    log: () => {},
    getStats: () => ({}),
    flush: () => {},
    restore: () => {}
  };
}