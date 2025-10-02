/**
 * Three-dimensional licensing system utilities
 *
 * This module provides utilities to display licensing, pricing, and access requirements
 * as separate dimensions, providing clearer information to users about dataset access.
 */

// LEGAL LICENSING - Clean categories for legal framework
const LICENSING_DISPLAY_NAMES = {
  'unknown': 'Unknown',
  'public_domain': 'Public Domain',
  'cc_by': 'Creative Commons BY',
  'cc_by_sa': 'Creative Commons BY-SA',
  'open_government': 'Open Government Licence',
  'proprietary': 'Proprietary License',
  // Legacy support for migration period
  'open_attribution': 'Open - Attribution Required',
  'open_registration': 'Open - Registration Required',
  'commercial': 'Commercial Licence',
  'restricted': 'Restricted Access',
  'academic_only': 'Academic Use Only',
  'open': 'Open Data'
};

// PRICING - Cost model for accessing data
const PRICING_DISPLAY_NAMES = {
  'unknown': 'Unknown',
  'free': 'Free',
  'paid': 'Paid',
  'freemium': 'Freemium',
  'subscription': 'Subscription'
};

// ACCESS REQUIREMENTS - Authentication/registration needs
const ACCESS_REQUIREMENTS_DISPLAY_NAMES = {
  'unknown': 'Unknown',
  'none': 'No Requirements',
  'registration': 'Registration Required',
  'approval': 'Approval Required',
  'authentication': 'Login Required'
};

// COLOUR CODING for different licensing types
const LICENSING_COLOURS = {
  'unknown': 'border-gray-300 bg-gray-50 text-gray-700',
  'public_domain': 'border-green-300 bg-green-50 text-green-700',
  'cc_by': 'border-green-300 bg-green-50 text-green-700',
  'cc_by_sa': 'border-green-300 bg-green-50 text-green-700',
  'open_government': 'border-blue-300 bg-blue-50 text-blue-700',
  'proprietary': 'border-purple-300 bg-purple-50 text-purple-700',
  // Legacy support
  'open_attribution': 'border-green-300 bg-green-50 text-green-700',
  'open_registration': 'border-yellow-300 bg-yellow-50 text-yellow-700',
  'commercial': 'border-purple-300 bg-purple-50 text-purple-700',
  'restricted': 'border-red-300 bg-red-50 text-red-700',
  'academic_only': 'border-orange-300 bg-orange-50 text-orange-700',
  'open': 'border-green-300 bg-green-50 text-green-700'
};

// COLOUR CODING for pricing models
const PRICING_COLOURS = {
  'unknown': 'border-gray-300 bg-gray-50 text-gray-700',
  'free': 'border-green-300 bg-green-50 text-green-700',
  'paid': 'border-red-300 bg-red-50 text-red-700',
  'freemium': 'border-yellow-300 bg-yellow-50 text-yellow-700',
  'subscription': 'border-orange-300 bg-orange-50 text-orange-700'
};

// COLOUR CODING for access requirements
const ACCESS_REQUIREMENTS_COLOURS = {
  'unknown': 'border-gray-300 bg-gray-50 text-gray-700',
  'none': 'border-green-300 bg-green-50 text-green-700',
  'registration': 'border-yellow-300 bg-yellow-50 text-yellow-700',
  'approval': 'border-orange-300 bg-orange-50 text-orange-700',
  'authentication': 'border-red-300 bg-red-50 text-red-700'
};

// ====================
// LICENSING FUNCTIONS
// ====================

/**
 * Convert a licensing database value to a user-friendly display name
 *
 * @param {string} licensing - The licensing database value (e.g., 'public_domain', 'cc_by')
 * @returns {string} User-friendly display name (e.g., 'Public Domain', 'Creative Commons BY')
 */
export function getLicensingDisplayName(licensing) {
  if (!licensing) {
    return 'Unknown';
  }

  return LICENSING_DISPLAY_NAMES[licensing.toLowerCase()] ||
         licensing.charAt(0).toUpperCase() + licensing.slice(1).replace(/_/g, ' ');
}

/**
 * Get CSS classes for licensing colour coding
 *
 * @param {string} licensing - The licensing database value
 * @returns {string} CSS classes for colour coding
 */
export function getLicensingColour(licensing) {
  if (!licensing) {
    return LICENSING_COLOURS.unknown;
  }

  return LICENSING_COLOURS[licensing.toLowerCase()] || LICENSING_COLOURS.unknown;
}

/**
 * Get a description for a licensing type
 *
 * @param {string} licensing - The licensing database value
 * @returns {string} Description of the licensing type
 */
export function getLicensingDescription(licensing) {
  const descriptions = {
    'unknown': 'Licensing terms not specified',
    'public_domain': 'No restrictions on use, modification, or redistribution',
    'cc_by': 'Creative Commons Attribution - free use with attribution',
    'cc_by_sa': 'Creative Commons Attribution Share-Alike - free use with attribution and same licence',
    'open_government': 'Open government data with specific attribution requirements',
    'proprietary': 'Proprietary license with specific terms and conditions',
    // Legacy support
    'open_attribution': 'Free to use with proper attribution to the source',
    'open_registration': 'Free to use but requires user registration or sign-up',
    'commercial': 'Requires payment or commercial licence agreement',
    'restricted': 'Access limited to specific users or purposes',
    'academic_only': 'Limited to academic and research use only',
    'open': 'Open data with minimal restrictions'
  };

  return descriptions[licensing?.toLowerCase()] || 'Licensing terms not specified';
}

// ====================
// PRICING FUNCTIONS
// ====================

/**
 * Convert a pricing database value to a user-friendly display name
 *
 * @param {string} pricing - The pricing database value (e.g., 'free', 'paid')
 * @returns {string} User-friendly display name (e.g., 'Free', 'Paid')
 */
export function getPricingDisplayName(pricing) {
  if (!pricing) {
    return 'Unknown';
  }

  return PRICING_DISPLAY_NAMES[pricing.toLowerCase()] ||
         pricing.charAt(0).toUpperCase() + pricing.slice(1).replace(/_/g, ' ');
}

/**
 * Get CSS classes for pricing colour coding
 *
 * @param {string} pricing - The pricing database value
 * @returns {string} CSS classes for colour coding
 */
export function getPricingColour(pricing) {
  if (!pricing) {
    return PRICING_COLOURS.unknown;
  }

  return PRICING_COLOURS[pricing.toLowerCase()] || PRICING_COLOURS.unknown;
}

/**
 * Get a description for a pricing model
 *
 * @param {string} pricing - The pricing database value
 * @returns {string} Description of the pricing model
 */
export function getPricingDescription(pricing) {
  const descriptions = {
    'unknown': 'Pricing information not available',
    'free': 'No cost to access or use this dataset',
    'paid': 'Requires payment to access this dataset',
    'freemium': 'Basic access is free, premium features require payment',
    'subscription': 'Requires ongoing subscription or membership'
  };

  return descriptions[pricing?.toLowerCase()] || 'Pricing information not available';
}

// ====================
// ACCESS REQUIREMENTS FUNCTIONS
// ====================

/**
 * Convert an access requirements database value to a user-friendly display name
 *
 * @param {string} accessRequirements - The access requirements database value (e.g., 'none', 'registration')
 * @returns {string} User-friendly display name (e.g., 'No Requirements', 'Registration Required')
 */
export function getAccessRequirementsDisplayName(accessRequirements) {
  if (!accessRequirements) {
    return 'Unknown';
  }

  return ACCESS_REQUIREMENTS_DISPLAY_NAMES[accessRequirements.toLowerCase()] ||
         accessRequirements.charAt(0).toUpperCase() + accessRequirements.slice(1).replace(/_/g, ' ');
}

/**
 * Get CSS classes for access requirements colour coding
 *
 * @param {string} accessRequirements - The access requirements database value
 * @returns {string} CSS classes for colour coding
 */
export function getAccessRequirementsColour(accessRequirements) {
  if (!accessRequirements) {
    return ACCESS_REQUIREMENTS_COLOURS.unknown;
  }

  return ACCESS_REQUIREMENTS_COLOURS[accessRequirements.toLowerCase()] || ACCESS_REQUIREMENTS_COLOURS.unknown;
}

/**
 * Get a description for access requirements
 *
 * @param {string} accessRequirements - The access requirements database value
 * @returns {string} Description of the access requirements
 */
export function getAccessRequirementsDescription(accessRequirements) {
  const descriptions = {
    'unknown': 'Access requirements not specified',
    'none': 'No registration or authentication required',
    'registration': 'Free registration or sign-up required',
    'approval': 'Manual approval or application process required',
    'authentication': 'Login credentials or account required'
  };

  return descriptions[accessRequirements?.toLowerCase()] || 'Access requirements not specified';
}

// ====================
// CONVENIENCE FUNCTIONS
// ====================

/**
 * Check if a dataset is completely free and open
 *
 * @param {Object} dataset - Dataset object with pricing and access_requirements
 * @returns {boolean} True if dataset is free and requires no registration
 */
export function isCompletelyFreeAndOpen(dataset) {
  return dataset.pricing === 'free' && dataset.access_requirements === 'none';
}

/**
 * Check if a dataset requires any form of user action
 *
 * @param {Object} dataset - Dataset object with pricing and access_requirements
 * @returns {boolean} True if dataset requires payment, registration, or approval
 */
export function requiresUserAction(dataset) {
  return dataset.pricing !== 'free' || dataset.access_requirements !== 'none';
}