import React, { useEffect, useState, useRef, useMemo } from 'react';
import { useTheme } from '../contexts/ThemeContext';

const CSSGlobeBackground = ({ 
  opacity = 0.06, 
  rotationSpeed = 0.002,
  showParticles = true,
  className = '',
  debug = false,
  // Responsive globe size: accepts CSS length (e.g. '120px', '22vw', 'clamp(...)') or number (px)
  size = 'clamp(96px, 22vw, 280px)'
}) => {
  const { theme: currentTheme } = useTheme();

  // Robust CSS opacity validator with comprehensive input handling
  const validateCSSOpacity = (input, fallback = 0.5) => {
    // Handle string inputs (including percentages)
    const s = String(input).trim();
    const isPct = /%$/.test(s);
    const num = Number(isPct ? s.slice(0, -1) : s);
    const raw = Number.isFinite(num) ? (isPct ? num / 100 : num) : fallback;
    const val = Math.max(0, Math.min(1, raw));

    // Validate CSS compatibility before returning
    if (typeof CSS !== 'undefined' && CSS.supports && CSS.supports('opacity', String(val))) {
      return val;
    }

    // Fallback DOM validation method
    try {
      const tmp = document.createElement('div');
      tmp.style.opacity = String(val);
      const isValid = tmp.style.opacity !== '';
      if (debug && !isValid) {
        console.warn('CSS opacity validation failed for:', input, '→', val, 'using fallback:', fallback);
      }
      return isValid ? val : fallback;
    } catch (e) {
      if (debug) console.warn('CSS validation error for opacity:', input, e.message, 'using fallback:', fallback);
      return fallback;
    }
  };

  // Cache for validated opacity values to prevent unnecessary recalculation
  const [opacityCache] = useState(new Map());

  // Helper to get cached or validate opacity
  const getCachedOpacity = (key, value, multiplier = 1) => {
    const cacheKey = `${key}-${value}-${multiplier}`;
    if (opacityCache.has(cacheKey)) {
      return opacityCache.get(cacheKey);
    }
    const validated = validateCSSOpacity(value * multiplier);
    opacityCache.set(cacheKey, validated);
    return validated;
  };

  // Theme-aware opacity calculation with validation
  const getThemeAwareOpacity = (baseOpacity) => {
    const validBase = validateCSSOpacity(baseOpacity, 0.06);

    let calculatedOpacity;
    switch (currentTheme) {
      case 'light':
        calculatedOpacity = validBase * 0.7;
        break;
      case 'stealth':
        calculatedOpacity = validBase * 1.3;
        break;
      default:
        calculatedOpacity = validBase;
    }

    const result = Math.max(0.01, calculatedOpacity);
    return validateCSSOpacity(result, 0.01);
  };

  // Get brand colours based on theme
  const getBrandColours = () => {
    const colours = {
      accent1: currentTheme === 'light' ? '#9968e8' : '#b88af4', // purple
      accent2: currentTheme === 'light' ? '#7d9bc9' : '#9bb1d6', // blue  
      accent3: currentTheme === 'light' ? '#4dd11a' : '#6bff25', // green
    };
    return colours;
  };

  const brandColours = getBrandColours();
  const finalOpacity = getThemeAwareOpacity(opacity);

  // Convert rotation speed to CSS animation duration (slower = longer duration)
  const animationDuration = Math.max(10, 1 / rotationSpeed / 10);

  // Pre-calculate all opacity values for CSS variables (memoized)
  const opacityValues = useMemo(() => ({
    globeMain: getCachedOpacity('globe-main', finalOpacity, 8),
    gridHigh: getCachedOpacity('grid-high', finalOpacity, 12),
    gridLow: getCachedOpacity('grid-low', finalOpacity, 8),
    particleBase: getCachedOpacity('particle-base', finalOpacity, 6),
    particlePeak: getCachedOpacity('particle-peak', finalOpacity, 10)
  }), [finalOpacity]);

  // Debug logging
  useEffect(() => {
    if (!debug) return;
    console.log('🌍 CSS Globe Component Debug Info:');
    console.log('- Component mounted:', true);
    console.log('- Props:', { opacity, rotationSpeed, showParticles, className, debug });
    console.log('- Current theme:', currentTheme);
    console.log('- Final opacity:', finalOpacity);
    console.log('- Globe opacity (×8):', finalOpacity * 8);
    console.log('- Brand colours:', brandColours);
    console.log('- Animation duration:', animationDuration + 's');
    console.log('- Particles count:', showParticles ? 50 : 0);
  }, [opacity, rotationSpeed, showParticles, className, debug, currentTheme, finalOpacity, brandColours, animationDuration]);

  const globeStyle = {
    width: 'var(--globe-size)',
    height: 'var(--globe-size)',
    borderRadius: '50%',
    border: debug ? '8px solid blue' : `1px solid ${brandColours.accent2}44`,
    opacity: debug ? 1 : opacityValues.globeMain,
    position: 'relative',
    background: debug 
      ? 'radial-gradient(circle, yellow 30%, orange 70%)' 
      : `
        radial-gradient(ellipse at 25% 25%, ${brandColours.accent3}33 0%, transparent 50%),
        radial-gradient(ellipse at 75% 35%, ${brandColours.accent1}22 0%, transparent 40%),
        radial-gradient(ellipse at 60% 75%, ${brandColours.accent2}33 0%, transparent 45%),
        radial-gradient(ellipse at 30% 60%, ${brandColours.accent3}22 0%, transparent 35%),
        radial-gradient(circle at 50% 50%, ${brandColours.accent2}11 30%, transparent 70%),
        linear-gradient(45deg, transparent 30%, ${brandColours.accent2}11 50%, transparent 70%)
      `,
    // Enhanced 3D sphere effect
    boxShadow: debug 
      ? '0 0 30px blue, inset 0 0 20px rgba(0,0,255,0.3)' 
      : `
        inset -30px -30px 80px ${brandColours.accent2}22,
        inset 30px 30px 80px ${brandColours.accent1}11,
        inset -10px -10px 40px ${brandColours.accent3}11,
        0 0 50px ${brandColours.accent2}22,
        0 0 20px ${brandColours.accent1}33
      `
  };

  // Generate particle positions and delays
  const particles = showParticles ? Array.from({ length: 50 }, (_, i) => ({
    id: i,
    delay: i * 0.1,
    size: Math.random() * 3 + 2
  })) : [];

  // Generate unique component ID for CSS isolation (persist across re-renders)
  const [componentId] = useState(() => `css-globe-${Math.random().toString(36).substr(2, 9)}`);

  // Reference for style element and cleanup
  const styleElementRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Inject styles into document head with single managed element
  useEffect(() => {
    const styleId = `css-globe-styles-${componentId}`;

    // Cancel any pending updates
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }

    // Throttle style updates with requestAnimationFrame
    animationFrameRef.current = requestAnimationFrame(() => {
      let styleElement = styleElementRef.current;

      // Create style element if it doesn't exist
      if (!styleElement || !document.head.contains(styleElement)) {
        // Remove any existing style with same ID
        const existingStyle = document.getElementById(styleId);
        if (existingStyle) {
          existingStyle.remove();
        }

        styleElement = document.createElement('style');
        styleElement.id = styleId;
        styleElement.setAttribute('data-globe-styles', 'true');
        document.head.appendChild(styleElement);
        styleElementRef.current = styleElement;
      }

      // Update style content
      styleElement.textContent = `
      @keyframes globeRotate-${componentId} {
        from { transform: rotate(0deg) rotateX(15deg) rotateY(0deg); }
        to { transform: rotate(360deg) rotateX(15deg) rotateY(10deg); }
      }

      @keyframes floatAround-${componentId} {
        0% { transform: translate3d(0, 0, 0) scale(1); }
        15% { transform: translate3d(20vw, 10vh, 0) scale(0.95); }
        30% { transform: translate3d(10vw, -15vh, 0) scale(1.05); }
        45% { transform: translate3d(-15vw, 5vh, 0) scale(0.9); }
        60% { transform: translate3d(-25vw, -10vh, 0) scale(1.1); }
        75% { transform: translate3d(-5vw, 20vh, 0) scale(1); }
        90% { transform: translate3d(15vw, -5vh, 0) scale(0.95); }
        100% { transform: translate3d(0, 0, 0) scale(1); }
      }

      @keyframes atmosphericPulse-${componentId} {
        0%, 100% { filter: brightness(1) blur(0px); }
        50% { filter: brightness(1.1) blur(1px); }
      }
      
      @keyframes globeGrid1-${componentId} {
        0% { transform: rotate(0deg) scaleX(1); opacity: ${debug ? 1 : opacityValues.gridHigh}; }
        25% { transform: rotate(90deg) scaleX(0.8); opacity: ${debug ? 0.8 : opacityValues.gridLow}; }
        50% { transform: rotate(180deg) scaleX(1); opacity: ${debug ? 1 : opacityValues.gridHigh}; }
        75% { transform: rotate(270deg) scaleX(0.8); opacity: ${debug ? 0.8 : opacityValues.gridLow}; }
        100% { transform: rotate(360deg) scaleX(1); opacity: ${debug ? 1 : opacityValues.gridHigh}; }
      }
      
      @keyframes globeGrid2-${componentId} {
        0% { transform: rotate(45deg) scaleX(0.8); opacity: ${debug ? 0.8 : opacityValues.gridLow}; }
        25% { transform: rotate(135deg) scaleX(1); opacity: ${debug ? 1 : opacityValues.gridHigh}; }
        50% { transform: rotate(225deg) scaleX(0.8); opacity: ${debug ? 0.8 : opacityValues.gridLow}; }
        75% { transform: rotate(315deg) scaleX(1); opacity: ${debug ? 1 : opacityValues.gridHigh}; }
        100% { transform: rotate(405deg) scaleX(0.8); opacity: ${debug ? 0.8 : opacityValues.gridLow}; }
      }

      @keyframes particleOrbit-${componentId} {
        from { transform: rotate(0deg) translateX(calc(var(--globe-size) / 2)) rotate(0deg); }
        to { transform: rotate(360deg) translateX(calc(var(--globe-size) / 2)) rotate(-360deg); }
      }

      @keyframes particlePulse-${componentId} {
        0%, 100% { opacity: ${debug ? 1 : opacityValues.particleBase}; transform: scale(1); }
        50% { opacity: ${debug ? 1 : opacityValues.particlePeak}; transform: scale(1.2); }
      }

      .css-globe-container-${componentId} {
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        perspective: 1000px;
        animation: floatAround-${componentId} 90s ease-in-out infinite;
        ${debug ? 'border: 5px solid lime; background: rgba(255,0,0,0.1);' : ''}
      }

      .globe-main-${componentId} {
        animation: 
          globeRotate-${componentId} ${animationDuration}s linear infinite,
          atmosphericPulse-${componentId} 8s ease-in-out infinite;
        transform-style: preserve-3d;
      }

      .globe-grid-line-${componentId} {
        position: absolute;
        top: 50%;
        left: 50%;
        width: var(--globe-size);
        height: 1px;
        background: ${debug ? 'blue' : `linear-gradient(90deg, transparent 0%, ${brandColours.accent2} 50%, transparent 100%)`};
        transform-origin: center;
      }

      .globe-latitude-line-${componentId} {
        position: absolute;
        left: 50%;
        width: var(--globe-size);
        height: 1px;
        background: ${debug ? 'red' : `linear-gradient(90deg, transparent 0%, ${brandColours.accent3}66 50%, transparent 100%)`};
        transform-origin: center;
        transform: translateX(-50%);
      }

      .globe-grid-line-${componentId}:nth-child(1) {
        animation: globeGrid1-${componentId} ${animationDuration}s linear infinite;
      }
      
      .globe-grid-line-${componentId}:nth-child(2) {
        animation: globeGrid2-${componentId} ${animationDuration}s linear infinite;
      }

      .globe-grid-line-${componentId}:nth-child(3) {
        animation: globeGrid1-${componentId} ${animationDuration * 1.2}s linear infinite reverse;
        height: 2px;
        opacity: 0.5;
      }

      .globe-grid-line-${componentId}:nth-child(4) {
        animation: globeGrid2-${componentId} ${animationDuration * 0.8}s linear infinite;
        width: calc(var(--globe-size) * 0.7);
        opacity: 0.7;
      }

      .particle-${componentId} {
        position: absolute;
        border-radius: 50%;
        background: ${debug ? 'magenta' : brandColours.accent1};
        animation: 
          particleOrbit-${componentId} ${animationDuration * 2}s linear infinite,
          particlePulse-${componentId} 3s ease-in-out infinite;
      }

      /* Reduced motion: disable animations for accessibility */
      @media (prefers-reduced-motion: reduce) {
        .css-globe-container-${componentId},
        .globe-main-${componentId},
        .globe-grid-line-${componentId},
        .globe-latitude-line-${componentId},
        .particle-${componentId} {
          animation: none !important;
          transform: none !important;
        }
      }
    `;

    });

    // Cleanup function
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      if (styleElementRef.current && document.head.contains(styleElementRef.current)) {
        styleElementRef.current.remove();
        styleElementRef.current = null;
      }
    };
  }, [componentId, opacityValues, brandColours, animationDuration, debug]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      if (styleElementRef.current && document.head.contains(styleElementRef.current)) {
        styleElementRef.current.remove();
      }
    };
  }, []);

  const sizeValue = typeof size === 'number' ? `${size}px` : size;

  return (
    <div 
      className={`fixed inset-0 overflow-visible pointer-events-none ${className}`}
      style={{ 
        mixBlendMode: debug ? 'normal' : 'screen'
      }}
      aria-hidden="true"
      role="presentation"
    >
      <div className={`css-globe-container-${componentId}`} style={{ '--globe-size': sizeValue }}>
        {/* Debug info display */}
        {debug && (
          <div style={{
            position: 'absolute',
            top: '10px',
            left: '10px',
            background: 'black',
            color: 'white',
            padding: '10px',
            fontSize: '12px',
            zIndex: 1000,
            borderRadius: '5px'
          }}>
            CSS Globe Debug<br/>
            Opacity: {finalOpacity}<br/>
            Theme: {currentTheme}<br/>
            Visible: {finalOpacity * 8 > 0.1 ? 'YES' : 'NO'}
          </div>
        )}
        
        {/* Main globe sphere */}
        <div className={`globe-main-${componentId}`} style={globeStyle}>
          {/* Vertical meridian lines (longitude) */}
          <div className={`globe-grid-line-${componentId}`} style={{ transform: 'translate(-50%, -50%)' }} />
          <div className={`globe-grid-line-${componentId}`} style={{ transform: 'translate(-50%, -50%)' }} />
          <div className={`globe-grid-line-${componentId}`} style={{ transform: 'translate(-50%, -50%)' }} />
          <div className={`globe-grid-line-${componentId}`} style={{ transform: 'translate(-50%, -50%)' }} />
          
          {/* Horizontal latitude lines */}
          <div className={`globe-latitude-line-${componentId}`} style={{ top: '25%' }} />
          <div className={`globe-latitude-line-${componentId}`} style={{ top: '50%' }} />
          <div className={`globe-latitude-line-${componentId}`} style={{ top: '75%' }} />
        </div>

        {/* Orbiting particles */}
        {particles.map(particle => (
          <div
            key={particle.id}
            className={`particle-${componentId}`}
            style={{
              width: `${particle.size}px`,
              height: `${particle.size}px`,
              left: '50%',
              top: '50%',
              transformOrigin: 'center',
              animationDelay: `${particle.delay}s, ${particle.delay * 0.5}s`
            }}
          />
        ))}
      </div>
    </div>
  );
};

export default CSSGlobeBackground;
