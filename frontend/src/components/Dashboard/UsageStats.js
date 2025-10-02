import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';

const UsageStats = ({ userProfile }) => {
  const { token } = useAuth();
  const [usageStats, setUsageStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true);
        const response = await fetch('/api/users/usage-stats/', {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        });
        if (!response.ok) {
          throw new Error('Failed to fetch usage statistics');
        }
        const data = await response.json();
        setUsageStats(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [token]);

  const fetchUsageStats = async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/users/usage-stats/', {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error('Failed to fetch usage statistics');
      }

      const data = await response.json();
      setUsageStats(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Current Usage</h3>
        <div className="space-y-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="animate-pulse">
              <div className="h-4 bg-gray-200 rounded w-1/4 mb-2"></div>
              <div className="h-6 bg-gray-200 rounded"></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Current Usage</h3>
        <div className="text-center text-red-600">
          <p>Failed to load usage statistics</p>
          <button 
            onClick={fetchUsageStats}
            className="mt-2 text-sm bg-red-600 text-white px-3 py-1 rounded hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  const currentUsage = usageStats?.current_usage;
  const usagePercentages = usageStats?.usage_percentages;
  const limits = usageStats?.limits;
  const exceededLimits = usageStats?.exceeded_limits;

  return (
    <div className="bg-white rounded-lg shadow border p-6">
      <div className="flex items-center justify-between mb-6">
        <h3 className="text-lg font-semibold text-gray-900">Current Usage</h3>
        <div className="text-sm text-gray-500">
          {currentUsage?.month_display}
        </div>
      </div>

      {exceededLimits && (
        <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
          <div className="flex items-center">
            <span className="text-red-500 text-xl mr-2">⚠️</span>
            <div>
              <h4 className="font-medium text-red-800">Usage Limit Exceeded</h4>
              <p className="text-sm text-red-700">
                You have exceeded your monthly limits. Consider upgrading your subscription.
              </p>
            </div>
          </div>
        </div>
      )}

      <div className="space-y-6">
        {/* Search Usage */}
        <UsageBar
          label="Searches"
          icon="🔍"
          current={currentUsage?.search_count || 0}
          limit={limits?.search_limit || 0}
          percentage={usagePercentages?.search || 0}
          unlimited={limits?.search_limit === -1}
        />

        {/* API Usage */}
        {userProfile?.has_api_access && (
          <UsageBar
            label="API Calls"
            icon="🔗"
            current={currentUsage?.api_call_count || 0}
            limit={limits?.api_limit || 0}
            percentage={usagePercentages?.api || 0}
            unlimited={limits?.api_limit === -1}
          />
        )}

        {/* Export Usage */}
        <UsageBar
          label="Exports"
          icon="📥"
          current={currentUsage?.export_count || 0}
          limit={null} // No explicit limit for exports
          percentage={0}
          unlimited={true}
        />
      </div>

      {/* Usage Tips */}
      <div className="mt-6 p-4 bg-blue-50 border border-blue-200 rounded-lg">
        <h4 className="font-medium text-blue-800 mb-2">💡 Usage Tips</h4>
        <ul className="text-sm text-blue-700 space-y-1">
          {userProfile?.subscription_tier === 'free' && (
            <>
              <li>• Upgrade to Pro for unlimited searches and API access</li>
              <li>• Usage resets on the 1st of each month</li>
            </>
          )}
          {userProfile?.subscription_tier === 'pro' && usagePercentages?.api > 80 && (
            <li>• Consider Enterprise tier for higher API limits</li>
          )}
          <li>• Use the API key for programmatic access</li>
          <li>• Cache results locally to reduce API calls</li>
        </ul>
      </div>

      <div className="mt-4 text-right">
        <button 
          onClick={fetchUsageStats}
          className="text-sm text-blue-600 hover:text-blue-800 transition-colors"
        >
          🔄 Refresh
        </button>
      </div>
    </div>
  );
};

const UsageBar = ({ label, icon, current, limit, percentage, unlimited }) => {
  const getProgressColor = () => {
    if (unlimited) return 'bg-green-500';
    if (percentage >= 90) return 'bg-red-500';
    if (percentage >= 75) return 'bg-yellow-500';
    return 'bg-blue-500';
  };

  const getBackgroundColor = () => {
    if (unlimited) return 'bg-green-100';
    if (percentage >= 90) return 'bg-red-100';
    if (percentage >= 75) return 'bg-yellow-100';
    return 'bg-blue-100';
  };

  const displayLimit = unlimited ? '∞' : (limit || 0).toLocaleString();
  const displayCurrent = current.toLocaleString();

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center">
          <span className="mr-2">{icon}</span>
          <span className="font-medium text-gray-700">{label}</span>
        </div>
        <div className="text-sm text-gray-600">
          {displayCurrent} / {displayLimit}
        </div>
      </div>
      
      <div className={`w-full ${getBackgroundColor()} rounded-full h-3 relative overflow-hidden`}>
        <div 
          className={`h-full ${getProgressColor()} transition-all duration-500 ease-out`}
          style={{ 
            width: unlimited ? '100%' : `${Math.min(percentage, 100)}%` 
          }}
        />
        {!unlimited && percentage > 100 && (
          <div className="absolute inset-0 bg-red-500 opacity-20 animate-pulse" />
        )}
      </div>
      
      <div className="mt-1 text-xs text-gray-500">
        {unlimited ? (
          <span className="text-green-600 font-medium">Unlimited</span>
        ) : (
          <span className={
            percentage >= 90 ? 'text-red-600 font-medium' :
            percentage >= 75 ? 'text-yellow-600 font-medium' :
            'text-gray-500'
          }>
            {percentage.toFixed(1)}% used
          </span>
        )}
      </div>
    </div>
  );
};

export default UsageStats;
