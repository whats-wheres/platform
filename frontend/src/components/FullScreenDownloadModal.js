import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { useTheme } from '../contexts/ThemeContext';
import './FullScreenDownloadModal.css';

const FullScreenDownloadModal = ({
  isOpen,
  onClose,
  title,
  children,
  className = ''
}) => {
  const { theme } = useTheme();
  const [isMobile, setIsMobile] = useState(false);
  const [isVisible, setIsVisible] = useState(false);

  // Mobile detection
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
    };

    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Handle modal visibility with animation
  useEffect(() => {
    if (isOpen) {
      // Slight delay to trigger animation
      setTimeout(() => setIsVisible(true), 10);
    } else {
      setIsVisible(false);
    }
  }, [isOpen]);

  // Handle escape key and body scroll
  useEffect(() => {
    const handleEscapeKey = (event) => {
      if (event.key === 'Escape' && isOpen) {
        onClose();
      }
    };

    if (isOpen) {
      document.addEventListener('keydown', handleEscapeKey);

      // Only prevent body scroll on desktop, allow it on mobile for better UX
      if (!isMobile) {
        document.body.style.overflow = 'hidden';
      } else {
        // On mobile, just prevent the background from scrolling while keeping modal scrollable
        document.body.style.position = 'fixed';
        document.body.style.top = '0';
        document.body.style.left = '0';
        document.body.style.right = '0';
        document.body.style.bottom = '0';
      }
    }

    return () => {
      document.removeEventListener('keydown', handleEscapeKey);

      // Reset body styles
      if (!isMobile) {
        document.body.style.overflow = 'unset';
      } else {
        document.body.style.position = 'unset';
        document.body.style.top = 'unset';
        document.body.style.left = 'unset';
        document.body.style.right = 'unset';
        document.body.style.bottom = 'unset';
      }
    };
  }, [isOpen, onClose, isMobile]);

  // Handle browser back button on mobile
  useEffect(() => {
    if (isMobile && isOpen) {
      const handlePopState = () => {
        onClose();
      };

      // Add a dummy history entry
      window.history.pushState({ modal: true }, '');
      window.addEventListener('popstate', handlePopState);

      return () => {
        window.removeEventListener('popstate', handlePopState);
        // Remove the dummy history entry if modal is still open
        if (window.history.state?.modal) {
          window.history.back();
        }
      };
    }
  }, [isMobile, isOpen, onClose]);

  if (!isOpen) return null;

  const modalClasses = [
    'fullscreen-download-modal',
    isMobile ? 'mobile' : 'desktop',
    theme === 'dark' ? 'dark' : '',
    theme === 'stealth' ? 'stealth' : '',
    isVisible ? 'visible' : '',
    className
  ].filter(Boolean).join(' ');

  const overlayClasses = [
    'fullscreen-download-overlay',
    isMobile ? 'mobile' : 'desktop',
    isVisible ? 'visible' : ''
  ].filter(Boolean).join(' ');

  const modalContent = (
    <div className={overlayClasses}>
      <div className={modalClasses}>
        {/* Mobile Header */}
        {isMobile && (
          <div className="fullscreen-download-header">
            <button
              className="fullscreen-download-back"
              onClick={onClose}
              aria-label="Close"
            >
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 12H5m7-7l-7 7 7 7" />
              </svg>
            </button>
            <h2 className="fullscreen-download-title">{title}</h2>
            <div className="fullscreen-download-spacer" />
          </div>
        )}

        {/* Desktop Header */}
        {!isMobile && (
          <div className="fullscreen-download-desktop-header">
            <h3>{title}</h3>
            <button
              className="fullscreen-download-close"
              onClick={onClose}
              aria-label="Close"
            >
              ×
            </button>
          </div>
        )}

        {/* Content */}
        <div className="fullscreen-download-content">
          {children}
        </div>
      </div>
    </div>
  );

  // Use portal to render in document.body for true full-screen behavior
  return createPortal(modalContent, document.body);
};

export default FullScreenDownloadModal;