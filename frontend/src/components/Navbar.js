import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bars3Icon, XMarkIcon } from '@heroicons/react/24/outline';
import { useAuth } from './contexts/AuthContext';
import ThemeToggle from './ThemeToggle';

const Navbar = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [isScrolled, setIsScrolled] = useState(false);
  const [isSupportOpen, setIsSupportOpen] = useState(false);
  const navigate = useNavigate();
  const { isAuthenticated, user, logout } = useAuth();

  // Handle scroll event for navbar styling
  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 50);
    };
    
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  // Handle click outside to close support dropdown
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (isSupportOpen && !event.target.closest('.support-dropdown')) {
        setIsSupportOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isSupportOpen]);


  return (
    <header className={`fixed top-0 w-full z-50 transition-all duration-300 ${
      isScrolled
        ? 'bg-white/90 backdrop-blur-md shadow-lg border-b border-slate-200'
        : 'bg-transparent'
    }`} role="banner">
      <div className="w-full px-6 xl:px-12">
        <div className="flex justify-between h-16">
          {/* Logo and brand */}
          <div className="flex items-center">
            <Link to="/" className="flex items-center space-x-3" aria-label="What's Where - Return to homepage">
              <div className="w-10 h-10 flex items-center justify-center relative">
                <svg width="32" height="32" viewBox="0 0 100 100" className="w-8 h-8" aria-hidden="true">
                  <defs>
                    <linearGradient id="logoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#b88af4" />
                      <stop offset="50%" stopColor="#9bb1d6" />
                      <stop offset="100%" stopColor="#6bff25" />
                    </linearGradient>
                  </defs>
                  <text
                    x="50"
                    y="70"
                    fontSize="60"
                    fontFamily="Raleway, sans-serif"
                    fontWeight="500"
                    textAnchor="middle"
                    fill="url(#logoGradient)"
                  >
                    W
                  </text>
                </svg>
              </div>
              <span className={`text-xl font-primary font-medium transition-colors ${
                isScrolled ? 'text-slate-900' : 'text-white'
              }`}>
                What's Where
              </span>
            </Link>
          </div>


          {/* Navigation links - desktop */}
          <nav className="hidden md:flex items-center space-x-8" role="navigation" aria-label="Main navigation">
            <Link
              to="/"
              className={`font-medium transition-colors hover:text-blue-600 ${
                isScrolled ? 'text-slate-700' : 'text-white'
              }`}
            >
              Home
            </Link>
            <Link
              to="/explore"
              className={`font-medium transition-colors hover:text-blue-600 ${
                isScrolled ? 'text-slate-700' : 'text-white'
              }`}
            >
              Explore
            </Link>

            {/* Support Dropdown */}
            <div className="relative support-dropdown">
              <button
                onClick={() => setIsSupportOpen(!isSupportOpen)}
                className={`font-medium transition-colors hover:text-blue-600 flex items-center ${
                  isScrolled ? 'text-slate-700' : 'text-white'
                }`}
                aria-expanded={isSupportOpen}
                aria-haspopup="true"
                aria-label="Support menu"
              >
                Support
                <svg className="ml-1 h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {isSupportOpen && (
                <div className="absolute right-0 mt-2 w-48 bg-white rounded-md shadow-lg border border-slate-200 z-50" role="menu" aria-label="Support options">
                  <div className="py-2">
                    <Link
                      to="/about"
                      className="block px-4 py-2 text-slate-700 hover:bg-slate-100 transition-colors"
                      onClick={() => setIsSupportOpen(false)}
                      role="menuitem"
                    >
                      About Platform
                    </Link>
                    <Link
                      to="/docs"
                      className="block px-4 py-2 text-slate-700 hover:bg-slate-100 transition-colors"
                      onClick={() => setIsSupportOpen(false)}
                      role="menuitem"
                    >
                      Documentation
                    </Link>
                    <Link
                      to="/docs#faq"
                      className="block px-4 py-2 text-slate-700 hover:bg-slate-100 transition-colors"
                      onClick={() => setIsSupportOpen(false)}
                      role="menuitem"
                    >
                      FAQ & Help
                    </Link>
                    <Link
                      to="/feedback"
                      className="block px-4 py-2 text-slate-700 hover:bg-slate-100 transition-colors"
                      onClick={() => setIsSupportOpen(false)}
                      role="menuitem"
                    >
                      Feedback
                    </Link>
                  </div>
                </div>
              )}
            </div>
            
            {isAuthenticated ? (
              <div className="flex items-center space-x-4">
                <ThemeToggle className="mr-2" />
                <Link
                  to="/dashboard"
                  className={`font-medium transition-colors hover:text-blue-600 ${
                    isScrolled ? 'text-slate-700' : 'text-white'
                  }`}
                >
                  Dashboard
                </Link>
                <span className={`text-sm ${
                  isScrolled ? 'text-slate-500' : 'text-white/70'
                }`} aria-label={`Logged in as ${user?.username || user?.email}`}>
                  {user?.username || user?.email}
                </span>
                <button
                  onClick={logout}
                  className={`px-4 py-2 text-sm font-medium rounded-lg transition-all duration-200 ${
                    isScrolled
                      ? 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                      : 'bg-white/10 text-white backdrop-blur-sm border border-white/20 hover:bg-white/20'
                  }`}
                  aria-label="Logout from account"
                >
                  Logout
                </button>
              </div>
            ) : (
              <div className="flex items-center space-x-4">
                <ThemeToggle className="mr-2" />
                <Link
                  to="/login"
                  className={`font-medium transition-colors hover:text-blue-600 ${
                    isScrolled ? 'text-slate-700' : 'text-white'
                  }`}
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  className={`px-4 py-2 text-sm font-medium rounded-lg transition-all duration-200 ${
                    isScrolled
                      ? 'bg-blue-600 text-white hover:bg-blue-700'
                      : 'bg-white text-slate-900 hover:bg-slate-100'
                  }`}
                  aria-label="Create new account"
                >
                  Get Started
                </Link>
              </div>
            )}
          </nav>

          {/* Mobile menu button */}
          <div className="md:hidden flex items-center">
            <button
              onClick={() => setIsOpen(!isOpen)}
              className={`p-2 rounded-md transition-colors ${
                isScrolled
                  ? 'text-slate-700 hover:bg-slate-100'
                  : 'text-white hover:bg-white/10'
              }`}
              aria-expanded={isOpen}
              aria-controls="mobile-menu"
              aria-label={isOpen ? 'Close mobile menu' : 'Open mobile menu'}
            >
              {isOpen ? (
                <XMarkIcon className="h-6 w-6" />
              ) : (
                <Bars3Icon className="h-6 w-6" />
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile menu */}
      {isOpen && (
        <nav id="mobile-menu" className="md:hidden bg-white/95 backdrop-blur-md border-b border-slate-200" role="navigation" aria-label="Mobile navigation">
          <div className="px-2 pt-2 pb-3 space-y-1">
            {/* Mobile navigation links */}
            <Link
              to="/"
              className="block px-3 py-2 rounded-md text-slate-700 hover:bg-slate-100 transition-colors"
              onClick={() => setIsOpen(false)}
            >
              Home
            </Link>
            <Link
              to="/explore"
              className="block px-3 py-2 rounded-md text-slate-700 hover:bg-slate-100 transition-colors"
              onClick={() => setIsOpen(false)}
            >
              Explore
            </Link>
            <Link
              to="/about"
              className="block px-3 py-2 rounded-md text-slate-700 hover:bg-slate-100 transition-colors"
              onClick={() => setIsOpen(false)}
            >
              About
            </Link>

            {/* Theme Toggle in Mobile Menu */}
            <div className="px-3 py-2">
              <div className="text-sm text-slate-600 mb-2">Theme</div>
              <ThemeToggle />
            </div>
          </div>
        </nav>
      )}
    </header>
  );
};

export default Navbar;