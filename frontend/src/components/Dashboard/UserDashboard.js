import React, { useState, useEffect } from 'react';
import apiClient from '../../utils/api';
import UsageStats from './UsageStats';
import APIKeyManager from './APIKeyManager';
import UsageHistory from './UsageHistory';
import AccountSettings from './AccountSettings';

const UserDashboard = () => {
  const [activeTab, setActiveTab] = useState('overview');
  const [userProfile, setUserProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchUserProfile();
  }, []);

  const fetchUserProfile = async () => {
    try {
      setLoading(true);
      const response = await apiClient.get('/users/profile/');
      const data = response.data;
      setUserProfile(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: '📊' },
    { id: 'usage', label: 'Usage Analytics', icon: '📈' },
    { id: 'api-keys', label: 'API Keys', icon: '🔑' },
    { id: 'settings', label: 'Account Settings', icon: '⚙️' }
  ];

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading dashboard...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center max-w-md">
          <div className="text-red-500 text-6xl mb-4">❌</div>
          <h2 className="text-2xl font-bold text-gray-900 mb-2">Error Loading Dashboard</h2>
          <p className="text-gray-600 mb-4">{error}</p>
          <button 
            onClick={fetchUserProfile}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors"
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white shadow">
        <div className="max-w-7xl mx-auto px-6 xl:px-12">
          <div className="py-6">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
                <p className="text-gray-600 mt-1">
                  Welcome back, {userProfile?.first_name || userProfile?.username}
                </p>
              </div>
              <div className="flex items-center space-x-4">
                <div className="text-right">
                  <div className="text-sm font-medium text-gray-900">
                    {userProfile?.subscription_tier_display}
                  </div>
                  <div className={`text-sm ${
                    userProfile?.subscription_active ? 'text-green-600' : 'text-red-600'
                  }`}>
                    {userProfile?.subscription_active ? 'Active' : 'Inactive'}
                  </div>
                </div>
                {!userProfile?.email_verified && (
                  <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 px-3 py-1 rounded-lg text-sm">
                    Email not verified
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="bg-white border-b">
        <div className="max-w-7xl mx-auto px-6 xl:px-12">
          <nav className="flex space-x-8">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`py-4 px-1 border-b-2 font-medium text-sm flex items-center space-x-2 transition-colors ${
                  activeTab === tab.id
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
              >
                <span>{tab.icon}</span>
                <span>{tab.label}</span>
              </button>
            ))}
          </nav>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-6 xl:px-12 py-8">
        {activeTab === 'overview' && (
          <DashboardOverview userProfile={userProfile} onRefresh={fetchUserProfile} />
        )}
        {activeTab === 'usage' && (
          <UsageHistory userProfile={userProfile} />
        )}
        {activeTab === 'api-keys' && (
          <APIKeyManager userProfile={userProfile} onUpdate={fetchUserProfile} />
        )}
        {activeTab === 'settings' && (
          <AccountSettings userProfile={userProfile} onUpdate={fetchUserProfile} />
        )}
      </div>
    </div>
  );
};

const DashboardOverview = ({ userProfile, onRefresh }) => {
  return (
    <div className="space-y-8">
      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-lg shadow border">
          <div className="flex items-center">
            <div className="p-2 bg-blue-100 rounded-lg">
              <span className="text-2xl">🔍</span>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Search Limit</p>
              <p className="text-2xl font-bold text-gray-900">
                {userProfile?.monthly_search_limit === -1 ? 'Unlimited' : userProfile?.monthly_search_limit}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow border">
          <div className="flex items-center">
            <div className="p-2 bg-green-100 rounded-lg">
              <span className="text-2xl">🔗</span>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">API Limit</p>
              <p className="text-2xl font-bold text-gray-900">
                {userProfile?.monthly_api_limit === 0 ? 'No Access' : 
                 userProfile?.monthly_api_limit === -1 ? 'Unlimited' : 
                 userProfile?.monthly_api_limit?.toLocaleString()}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow border">
          <div className="flex items-center">
            <div className="p-2 bg-purple-100 rounded-lg">
              <span className="text-2xl">📊</span>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Subscription</p>
              <p className="text-2xl font-bold text-gray-900">
                {userProfile?.subscription_tier_display}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow border">
          <div className="flex items-center">
            <div className="p-2 bg-yellow-100 rounded-lg">
              <span className="text-2xl">⚡</span>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Status</p>
              <p className={`text-2xl font-bold ${
                userProfile?.subscription_active ? 'text-green-600' : 'text-red-600'
              }`}>
                {userProfile?.subscription_active ? 'Active' : 'Inactive'}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Usage Statistics */}
      <UsageStats userProfile={userProfile} />

      {/* Quick Actions */}
      <div className="bg-white rounded-lg shadow border p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Quick Actions</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {!userProfile?.email_verified && (
            <div className="border border-yellow-300 bg-yellow-50 rounded-lg p-4">
              <h4 className="font-medium text-yellow-800">Verify Email</h4>
              <p className="text-sm text-yellow-700 mt-1">
                Verify your email to access all features
              </p>
              <button 
                onClick={() => {/* Implement resend verification */}}
                className="mt-3 text-sm bg-yellow-600 text-white px-3 py-1 rounded hover:bg-yellow-700 transition-colors"
              >
                Resend Verification
              </button>
            </div>
          )}

          {userProfile?.subscription_tier === 'free' && (
            <div className="border border-blue-300 bg-blue-50 rounded-lg p-4">
              <h4 className="font-medium text-blue-800">Upgrade to Pro</h4>
              <p className="text-sm text-blue-700 mt-1">
                Get unlimited searches and API access
              </p>
              <button className="mt-3 text-sm bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700 transition-colors">
                View Plans
              </button>
            </div>
          )}

          <div className="border border-gray-300 bg-gray-50 rounded-lg p-4">
            <h4 className="font-medium text-gray-800">API Documentation</h4>
            <p className="text-sm text-gray-700 mt-1">
              Learn how to integrate with our API
            </p>
            <a 
              href="/docs/api" 
              className="mt-3 inline-block text-sm bg-gray-600 text-white px-3 py-1 rounded hover:bg-gray-700 transition-colors"
            >
              View Docs
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};

export default UserDashboard;
