import apiClient from './api';

/**
 * Track a dataset download and get the redirect URL
 * @param {string} datasetId - The dataset ID to track
 * @returns {Promise<string>} - The redirect URL to open
 */
export const trackDatasetDownload = async (datasetId) => {
  try {
    const response = await apiClient.get(`/datasets/datasets/${datasetId}/track-download/`);

    if (response.data.success) {
      return response.data.redirect_url;
    } else {
      throw new Error(response.data.message || 'Download tracking failed');
    }
  } catch (error) {
    console.error('Error tracking dataset download:', error);
    throw error;
  }
};

/**
 * Track and open a dataset download with error handling
 * @param {string} datasetId - The dataset ID to track
 * @param {Function} fallbackAction - Fallback function to call if tracking fails
 */
export const trackAndOpenDatasetDownload = async (datasetId, fallbackAction) => {
  try {
    const redirectUrl = await trackDatasetDownload(datasetId);
    window.open(redirectUrl, '_blank');
  } catch (error) {
    console.error('Download tracking failed, using fallback:', error);
    if (fallbackAction) {
      fallbackAction();
    }
  }
};