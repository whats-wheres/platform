import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { useTheme } from '../contexts/ThemeContext';

const AnimatedBackground = ({ 
  theme = 'default', 
  opacity = 0.15, 
  speed = 8,
  showShapes = true 
}) => {
  const { theme: currentTheme } = useTheme();
  // Always call the hook unconditionally to satisfy Rules of Hooks
  const prefersReducedMotion = useReducedMotion();
  
  // Adjust opacity based on current theme - lighter for light mode
  const themeAwareOpacity = currentTheme === 'light' ? opacity * 0.6 : opacity;
  // Animation variants for gradient
  const gradientVariants = {
    animate: {
      backgroundPosition: ['0% 50%', '100% 50%', '0% 50%'],
      transition: {
        duration: speed,
        repeat: Infinity,
        ease: 'linear'
      }
    }
  };

  // Floating shapes variants
  const floatingVariants = {
    animate: {
      y: [-10, 10, -10],
      rotate: [-2, 2, -2],
      scale: [1, 1.05, 1],
      transition: {
        duration: 6,
        repeat: Infinity,
        repeatType: 'reverse',
        ease: 'easeInOut'
      }
    }
  };

  // Theme configurations
  const themes = {
    default: {
      gradients: [
        'rgba(184, 138, 244, 0.2)',
        'rgba(155, 177, 214, 0.2)', 
        'rgba(107, 255, 37, 0.2)'
      ],
      shapes: [
        { color: 'var(--brand-accent-1)', radius: '30%' },
        { color: 'var(--brand-accent-2)', radius: '50%' },
        { color: 'var(--brand-accent-3)', radius: '40%' }
      ]
    },
    tech: {
      gradients: [
        'rgba(59, 130, 246, 0.2)', // Blue
        'rgba(139, 92, 246, 0.2)', // Purple  
        'rgba(16, 185, 129, 0.2)'  // Green
      ],
      shapes: [
        { color: 'linear-gradient(135deg, #3b82f6, #8b5cf6)', radius: '20%' },
        { color: 'linear-gradient(135deg, #8b5cf6, #10b981)', radius: '60%' },
        { color: 'linear-gradient(135deg, #10b981, #3b82f6)', radius: '35%' }
      ]
    },
    earth: {
      gradients: [
        'rgba(34, 197, 94, 0.2)',  // Green
        'rgba(59, 130, 246, 0.2)', // Blue
        'rgba(168, 85, 247, 0.2)'  // Purple
      ],
      shapes: [
        { color: 'linear-gradient(135deg, #22c55e, #3b82f6)', radius: '50%' },
        { color: 'linear-gradient(135deg, #3b82f6, #a855f7)', radius: '30%' },
        { color: 'linear-gradient(135deg, #a855f7, #22c55e)', radius: '45%' }
      ]
    },
    trending: {
      gradients: [
        'rgba(239, 68, 68, 0.2)',  // Red
        'rgba(245, 101, 101, 0.2)', // Light red
        'rgba(251, 146, 60, 0.2)'  // Orange
      ],
      shapes: [
        { color: 'linear-gradient(135deg, #ef4444, #f59e0b)', radius: '25%' },
        { color: 'linear-gradient(135deg, #f59e0b, #f97316)', radius: '55%' },
        { color: 'linear-gradient(135deg, #f97316, #ef4444)', radius: '40%' }
      ]
    },
    premium: {
      gradients: [
        'rgba(168, 85, 247, 0.2)', // Purple
        'rgba(217, 119, 6, 0.2)',  // Gold
        'rgba(236, 72, 153, 0.2)'  // Pink
      ],
      shapes: [
        { color: 'linear-gradient(135deg, #a855f7, #d97706)', radius: '35%' },
        { color: 'linear-gradient(135deg, #d97706, #ec4899)', radius: '50%' },
        { color: 'linear-gradient(135deg, #ec4899, #a855f7)', radius: '30%' }
      ]
    },
    matrix: {
      gradients: [
        'rgba(34, 197, 94, 0.2)',  // Matrix green
        'rgba(16, 185, 129, 0.2)', // Emerald
        'rgba(5, 150, 105, 0.2)'   // Dark green
      ],
      shapes: [
        { color: 'linear-gradient(135deg, #22c55e, #10b981)', radius: '15%' },
        { color: 'linear-gradient(135deg, #10b981, #059669)', radius: '65%' },
        { color: 'linear-gradient(135deg, #059669, #22c55e)', radius: '25%' }
      ]
    }
  };

  const selectedTheme = themes[theme] || themes.default;
  
  // Safety check - ensure shapes exist for floating shapes
  const hasShapes = selectedTheme && selectedTheme.shapes && selectedTheme.shapes.length >= 3;

  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none z-[1]" aria-hidden="true" role="presentation">
      {/* Animated gradient mesh */}
      <motion.div
        className="absolute inset-0"
        variants={gradientVariants}
        animate={prefersReducedMotion ? undefined : 'animate'}
        style={{
          opacity: themeAwareOpacity,
          background: `
            radial-gradient(circle at 20% 80%, ${selectedTheme.gradients[0]} 0%, transparent 50%),
            radial-gradient(circle at 80% 20%, ${selectedTheme.gradients[1]} 0%, transparent 50%),
            radial-gradient(circle at 40% 40%, ${selectedTheme.gradients[2]} 0%, transparent 50%)
          `,
          backgroundSize: '400% 400%'
        }}
      />

      {/* Floating geometric shapes */}
      {showShapes && hasShapes && (
        <>
          <motion.div
            className="absolute top-20 left-10 w-20 h-20"
            variants={floatingVariants}
            animate={prefersReducedMotion ? undefined : 'animate'}
            style={{
              opacity: themeAwareOpacity * 1.3,
              background: selectedTheme.shapes[0].color,
              borderRadius: selectedTheme.shapes[0].radius,
              filter: 'blur(1px)'
            }}
          />
          
          <motion.div
            className="absolute top-40 right-20 w-16 h-16"
            variants={floatingVariants}
            animate={prefersReducedMotion ? undefined : 'animate'}
            style={{
              opacity: themeAwareOpacity * 1.3,
              background: selectedTheme.shapes[1].color,
              borderRadius: selectedTheme.shapes[1].radius,
              filter: 'blur(1px)',
              animationDelay: '2s'
            }}
          />

          <motion.div
            className="absolute bottom-32 left-1/4 w-12 h-12"
            variants={floatingVariants}
            animate={prefersReducedMotion ? undefined : 'animate'}
            style={{
              opacity: themeAwareOpacity * 1.3,
              background: selectedTheme.shapes[2].color,
              borderRadius: selectedTheme.shapes[2].radius,
              filter: 'blur(1px)',
              animationDelay: '4s'
            }}
          />

          <motion.div
            className="absolute top-1/3 right-1/3 w-8 h-8"
            variants={floatingVariants}
            animate={prefersReducedMotion ? undefined : 'animate'}
            style={{
              opacity: themeAwareOpacity * 1.2,
              background: selectedTheme.shapes[0].color,
              borderRadius: '50%',
              filter: 'blur(2px)',
              animationDelay: '1s'
            }}
          />
        </>
      )}
    </div>
  );
};

export default AnimatedBackground;
