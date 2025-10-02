import React, { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';

const APIKeyManager = ({ userProfile, onUpdate }) => {
  const { token } = useAuth();
  const [showKey, setShowKey] = useState(false);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const handleRefreshKey = async () => {
    if (!showConfirm) {
      setShowConfirm(true);
      return;
    }
    
    setShowConfirm(false);

    setLoading(true);
    try {
      const response = await fetch('/api/users/refresh-api-key/', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error('Failed to refresh API key');
      }

      await response.json();
      
      // Update the user profile with new key
      if (onUpdate) {
        onUpdate();
      }

      alert('API key refreshed successfully! Make sure to update your applications with the new key.');
    } catch (error) {
      console.error('Failed to refresh API key:', error);
      alert('Failed to refresh API key. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = async () => {
    try {
      await navigator.clipboard.writeText(userProfile?.api_key || '');
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (error) {
      console.error('Failed to copy to clipboard:', error);
      alert('Failed to copy to clipboard');
    }
  };

  const maskApiKey = (key) => {
    if (!key) return '';
    return key.substring(0, 8) + '••••••••••••••••' + key.substring(key.length - 4);
  };

  return (
    <div className="space-y-6">
      {/* API Key Display */}
      <div className="bg-white rounded-lg shadow border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">API Key Management</h3>
          {userProfile?.has_api_access ? (
            <div className="text-sm text-green-600 font-medium">✅ API Access Enabled</div>
          ) : (
            <div className="text-sm text-gray-500">❌ API Access Disabled</div>
          )}
        </div>

        {!userProfile?.has_api_access ? (
          <div className="text-center py-8">
            <div className="text-4xl mb-4">🔒</div>
            <h4 className="text-lg font-medium text-gray-900 mb-2">API Access Not Available</h4>
            <p className="text-gray-600 mb-4">
              API access requires a Pro or Enterprise subscription.
            </p>
            <button className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors">
              Upgrade Subscription
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Your API Key
              </label>
              <div className="flex items-center space-x-2">
                <div className="flex-1 font-mono text-sm bg-gray-100 border border-gray-300 rounded px-3 py-2">
                  {showKey ? userProfile?.api_key : maskApiKey(userProfile?.api_key)}
                </div>
                <button
                  onClick={() => setShowKey(!showKey)}
                  className="px-3 py-2 text-sm border border-gray-300 rounded hover:bg-gray-50 transition-colors"
                >
                  {showKey ? '👁️' : '👁️‍🗨️'}
                </button>
                <button
                  onClick={copyToClipboard}
                  className={`px-3 py-2 text-sm border rounded transition-colors ${
                    copied 
                      ? 'border-green-300 bg-green-50 text-green-700' 
                      : 'border-gray-300 hover:bg-gray-50'
                  }`}
                >
                  {copied ? '✓ Copied' : '📋 Copy'}
                </button>
              </div>
            </div>

            <div className="flex justify-between items-center pt-4 border-t border-gray-200">
              <div>
                <h4 className="font-medium text-gray-900">Regenerate API Key</h4>
                <p className="text-sm text-gray-600">
                  Generate a new API key. Your current key will stop working immediately.
                </p>
              </div>
              <button
                onClick={handleRefreshKey}
                disabled={loading}
                className="bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 transition-colors disabled:opacity-50"
              >
                {loading ? 'Generating...' : 'Regenerate Key'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* API Usage Instructions */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">API Usage Instructions</h3>
        
        <div className="space-y-6">
          {/* Authentication */}
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Authentication</h4>
            <p className="text-sm text-gray-600 mb-3">
              Include your API key in the request headers:
            </p>
            <div className="bg-gray-900 text-green-400 p-4 rounded-lg font-mono text-sm overflow-x-auto">
              <div>curl -H "X-API-Key: YOUR_API_KEY" \</div>
              <div className="ml-4">https://api.whatswhere.com/api/datasets/</div>
            </div>
          </div>

          {/* Alternative Authentication */}
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Alternative Authentication</h4>
            <p className="text-sm text-gray-600 mb-3">
              You can also use the Authorization header:
            </p>
            <div className="bg-gray-900 text-green-400 p-4 rounded-lg font-mono text-sm overflow-x-auto">
              <div>curl -H "Authorization: Bearer YOUR_API_KEY" \</div>
              <div className="ml-4">https://api.whatswhere.com/api/datasets/</div>
            </div>
          </div>

          {/* JavaScript Example */}
          <div>
            <h4 className="font-medium text-gray-900 mb-2">JavaScript Example</h4>
            <div className="bg-gray-900 text-green-400 p-4 rounded-lg font-mono text-sm overflow-x-auto">
              <div className="text-blue-400">const</div> response = <div className="text-blue-400">await</div> fetch('<div className="text-yellow-400">https://api.whatswhere.com/api/datasets/</div>', {'{'}
              <div className="ml-4">headers: {'{'}</div>
              <div className="ml-8">'<div className="text-yellow-400">X-API-Key</div>': '<div className="text-yellow-400">YOUR_API_KEY</div>',</div>
              <div className="ml-8">'<div className="text-yellow-400">Content-Type</div>': '<div className="text-yellow-400">application/json</div>'</div>
              <div className="ml-4">{'}'}</div>
              <div>{'});'}</div>
            </div>
          </div>

          {/* Python Example */}
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Python Example</h4>
            <div className="bg-gray-900 text-green-400 p-4 rounded-lg font-mono text-sm overflow-x-auto">
              <div><span className="text-blue-400">import</span> requests</div>
              <div></div>
              <div>headers = {'{'}</div>
              <div className="ml-4">'<span className="text-yellow-400">X-API-Key</span>': '<span className="text-yellow-400">YOUR_API_KEY</span>',</div>
              <div className="ml-4">'<span className="text-yellow-400">Content-Type</span>': '<span className="text-yellow-400">application/json</span>'</div>
              <div>{'}'}</div>
              <div></div>
              <div>response = requests.get(</div>
              <div className="ml-4">'<span className="text-yellow-400">https://api.whatswhere.com/api/datasets/</span>',</div>
              <div className="ml-4">headers=headers</div>
              <div>)</div>
            </div>
          </div>
        </div>
      </div>

      {/* Rate Limits and Best Practices */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Rate Limits & Best Practices</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Your Current Limits</h4>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Monthly API Calls:</span>
                <span className="font-medium">
                  {userProfile?.monthly_api_limit === -1 ? 'Unlimited' : 
                   userProfile?.monthly_api_limit === 0 ? 'No Access' :
                   userProfile?.monthly_api_limit?.toLocaleString()}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Rate Limit:</span>
                <span className="font-medium">
                  {userProfile?.subscription_tier === 'pro' ? '417 requests/hour' :
                   userProfile?.subscription_tier === 'enterprise' ? '1389 requests/hour' :
                   'No API access'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Subscription:</span>
                <span className="font-medium">{userProfile?.subscription_tier_display}</span>
              </div>
            </div>
          </div>

          <div>
            <h4 className="font-medium text-gray-900 mb-2">Best Practices</h4>
            <ul className="space-y-1 text-sm text-gray-600">
              <li>• Cache responses to reduce API calls</li>
              <li>• Use pagination for large datasets</li>
              <li>• Handle rate limit errors gracefully</li>
              <li>• Store your API key securely</li>
              <li>• Monitor your usage regularly</li>
              <li>• Use specific filters to reduce payload size</li>
            </ul>
          </div>
        </div>

        <div className="mt-6 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
          <h4 className="font-medium text-yellow-800 mb-2">⚠️ Security Notice</h4>
          <ul className="text-sm text-yellow-700 space-y-1">
            <li>• Never expose your API key in client-side code</li>
            <li>• Use environment variables to store your key</li>
            <li>• Regenerate your key if you suspect it's been compromised</li>
            <li>• Monitor your usage for unexpected activity</li>
          </ul>
        </div>
      </div>

      {/* API Documentation Links */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">API Documentation</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <a 
            href="/docs/api/getting-started" 
            className="block p-4 border border-gray-200 rounded-lg hover:border-gray-300 transition-colors"
          >
            <div className="text-2xl mb-2">🚀</div>
            <h4 className="font-medium text-gray-900">Getting Started</h4>
            <p className="text-sm text-gray-600 mt-1">Learn the basics of our API</p>
          </a>

          <a 
            href="/docs/api/reference" 
            className="block p-4 border border-gray-200 rounded-lg hover:border-gray-300 transition-colors"
          >
            <div className="text-2xl mb-2">📚</div>
            <h4 className="font-medium text-gray-900">API Reference</h4>
            <p className="text-sm text-gray-600 mt-1">Complete endpoint documentation</p>
          </a>

          <a 
            href="/docs/api/examples" 
            className="block p-4 border border-gray-200 rounded-lg hover:border-gray-300 transition-colors"
          >
            <div className="text-2xl mb-2">💡</div>
            <h4 className="font-medium text-gray-900">Code Examples</h4>
            <p className="text-sm text-gray-600 mt-1">Sample implementations</p>
          </a>
        </div>
      </div>
      
      {/* Confirmation Dialog */}
      {showConfirm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full mx-4">
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Confirm API Key Regeneration</h3>
            <p className="text-gray-600 mb-6">
              Are you sure you want to generate a new API key? Your current key will stop working immediately.
            </p>
            <div className="flex space-x-3">
              <button
                onClick={handleRefreshKey}
                disabled={loading}
                className="flex-1 bg-red-600 text-white py-2 px-4 rounded-lg hover:bg-red-700 transition-colors disabled:opacity-50"
              >
                {loading ? 'Generating...' : 'Yes, Regenerate'}
              </button>
              <button
                onClick={() => setShowConfirm(false)}
                className="flex-1 bg-gray-200 text-gray-800 py-2 px-4 rounded-lg hover:bg-gray-300 transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default APIKeyManager;
