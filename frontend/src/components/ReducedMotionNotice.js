import React, { useState, useEffect } from 'react';
import { useReducedMotion } from '../hooks/useReducedMotion';

const ReducedMotionNotice = () => {
  const prefersReducedMotion = useReducedMotion();
  const [isVisible, setIsVisible] = useState(false);
  const [isDismissed, setIsDismissed] = useState(false);

  useEffect(() => {
    // Check if user has already dismissed this notice
    const dismissed = localStorage.getItem('reducedMotionNoticeDismissed');

    if (prefersReducedMotion && !dismissed) {
      // Show notice after a short delay
      const timer = setTimeout(() => {
        setIsVisible(true);
      }, 2000);

      return () => clearTimeout(timer);
    }
  }, [prefersReducedMotion]);

  const handleDismiss = () => {
    setIsVisible(false);
    setIsDismissed(true);
    localStorage.setItem('reducedMotionNoticeDismissed', 'true');
  };

  if (!prefersReducedMotion || isDismissed) {
    return null;
  }

  return (
    <div className={`reduced-motion-notice ${isVisible ? 'visible' : ''}`}>
      <button onClick={handleDismiss} aria-label="Dismiss notice">
        ×
      </button>
      <p style={{ margin: 0, fontSize: '0.875rem', lineHeight: '1.4' }}>
        <strong>Reduced Motion Enabled</strong>
        <br />
        Animations are minimised based on your system preferences.
        For more information, visit{' '}
        <a
          href="https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion"
          target="_blank"
          rel="noopener noreferrer"
        >
          MDN Web Docs
        </a>
      </p>
    </div>
  );
};

export default ReducedMotionNotice;