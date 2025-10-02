import React from 'react';

const Logo = ({ size = 'md', className = '', showText = true }) => {
  const sizeClasses = {
    xs: 'w-4 h-4',
    sm: 'w-6 h-6',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
    xl: 'w-16 h-16',
    '2xl': 'w-24 h-24'
  };

  const textSizes = {
    xs: 'text-xs',
    sm: 'text-sm',
    md: 'text-xl',
    lg: 'text-2xl',
    xl: 'text-3xl',
    '2xl': 'text-4xl'
  };

  return (
    <div className={`flex items-center space-x-3 ${className}`}>
      <img 
        src="/logo.svg" 
        alt="What's Where? Logo" 
        className={`${sizeClasses[size]} transition-transform duration-200 hover:scale-110`}
      />
      {showText && (
        <span className={`${textSizes[size]} font-bold text-slate-900 dark:text-slate-100 stealth:text-slate-200 transition-colors`}>
          What's Where?
        </span>
      )}
    </div>
  );
};

// PropTypes would go here if needed

export default Logo;