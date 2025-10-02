import React from 'react';
import { motion } from 'framer-motion';

const Section = ({
  children,
  className = '',
  style = {},
  title,
  subtitle,
  centerContent = false,
  as = 'section',
  ariaLabel,
  ariaLabelledBy,
  role,
  id
}) => {
  const Component = as;
  const titleId = id ? `${id}-heading` : undefined;

  const sectionProps = {
    className: `py-24 relative overflow-hidden ${className}`,
    style: {
      background: 'rgba(255, 255, 255, 0.02)',
      backdropFilter: 'blur(5px)',
      ...style
    },
    ...(role && { role }),
    ...(ariaLabel && { 'aria-label': ariaLabel }),
    ...(ariaLabelledBy && { 'aria-labelledby': ariaLabelledBy }),
    ...(titleId && { 'aria-labelledby': titleId }),
    ...(id && { id })
  };

  return (
    <Component {...sectionProps}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        {(title || subtitle) && (
          <motion.header
            className={`mb-16 ${centerContent ? 'text-center' : ''}`}
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            viewport={{ once: true }}
          >
            {title && (
              <h2 className="heading-2 mb-4" {...(titleId && { id: titleId })}>
                {title}
              </h2>
            )}
            {subtitle && (
              <p className={`text-xl text-muted font-secondary ${centerContent ? 'max-w-3xl mx-auto' : ''}`}>
                {subtitle}
              </p>
            )}
          </motion.header>
        )}
        {children}
      </div>
    </Component>
  );
};

export default Section;