/**
 * Secure Token Storage Utility
 * 
 * This utility provides secure methods for storing authentication tokens.
 * Currently wraps localStorage with encryption, but can be migrated to 
 * httpOnly cookies for enhanced security.
 */

// Simple encryption/decryption for localStorage (temporary solution)
class SecureStorage {
  constructor() {
    // In production, this key should be derived from user session or server
    this.encryptionKey = 'user-session-derived-key'; // Placeholder
  }

  // Simple XOR encryption (for development - use proper crypto in production)
  encrypt(text) {
    let result = '';
    for (let i = 0; i < text.length; i++) {
      result += String.fromCharCode(
        text.charCodeAt(i) ^ this.encryptionKey.charCodeAt(i % this.encryptionKey.length)
      );
    }
    return btoa(result);
  }

  decrypt(encryptedText) {
    try {
      const text = atob(encryptedText);
      let result = '';
      for (let i = 0; i < text.length; i++) {
        result += String.fromCharCode(
          text.charCodeAt(i) ^ this.encryptionKey.charCodeAt(i % this.encryptionKey.length)
        );
      }
      return result;
    } catch (error) {
      console.error('Token decryption failed:', error);
      return null;
    }
  }

  setItem(key, value) {
    try {
      const encrypted = this.encrypt(value);
      localStorage.setItem(`secure_${key}`, encrypted);
      return true;
    } catch (error) {
      console.error('Secure storage set failed:', error);
      return false;
    }
  }

  getItem(key) {
    try {
      const encrypted = localStorage.getItem(`secure_${key}`);
      if (!encrypted) return null;
      return this.decrypt(encrypted);
    } catch (error) {
      console.error('Secure storage get failed:', error);
      return null;
    }
  }

  removeItem(key) {
    try {
      localStorage.removeItem(`secure_${key}`);
      return true;
    } catch (error) {
      console.error('Secure storage remove failed:', error);
      return false;
    }
  }

  clear() {
    try {
      // Remove all secure storage items
      const keys = Object.keys(localStorage);
      keys.forEach(key => {
        if (key.startsWith('secure_')) {
          localStorage.removeItem(key);
        }
      });
      return true;
    } catch (error) {
      console.error('Secure storage clear failed:', error);
      return false;
    }
  }
}

// Future: Cookie-based secure storage implementation
class SecureCookieStorage {
  setToken(name, value, options = {}) {
    // This would set httpOnly, secure, sameSite cookies via backend API
    // Implementation requires backend cookie handling
    console.warn('Cookie-based storage not yet implemented - using localStorage fallback');
    return new SecureStorage().setItem(name, value);
  }

  getToken(name) {
    // This would read from httpOnly cookies via backend API call
    console.warn('Cookie-based storage not yet implemented - using localStorage fallback');
    return new SecureStorage().getItem(name);
  }

  removeToken(name) {
    // This would clear the httpOnly cookie
    console.warn('Cookie-based storage not yet implemented - using localStorage fallback');
    return new SecureStorage().removeItem(name);
  }
}

// Export the appropriate storage method
const secureStorage = new SecureStorage();
const cookieStorage = new SecureCookieStorage();

export { secureStorage, cookieStorage };
export default secureStorage;

// Migration utility for existing localStorage tokens
export const migrateToSecureStorage = () => {
  try {
    // Migrate existing tokens to encrypted storage
    const existingTokens = {
      access_token: localStorage.getItem('access_token'),
      refresh_token: localStorage.getItem('refresh_token'),
      user_data: localStorage.getItem('user_data')
    };

    Object.entries(existingTokens).forEach(([key, value]) => {
      if (value) {
        secureStorage.setItem(key, value);
        localStorage.removeItem(key); // Remove unencrypted version
      }
    });

    console.log('Token migration to secure storage completed');
    return true;
  } catch (error) {
    console.error('Token migration failed:', error);
    return false;
  }
};