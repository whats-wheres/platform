# Authentication System Implementation

## 🎯 Overview

The authentication system supports the freemium business model with secure user registration, login, and tier-based access control. This document provides complete implementation details for developers.

## 🏗️ Architecture Components

### **Authentication Flow**
```
Registration → Email Verification → Login → JWT Token → API Access
     ↓              ↓                ↓         ↓           ↓
   User DB      Email Service    Token Store  Middleware  Resource
```

### **Database Schema**
```sql
-- Extended Django User model
CREATE TABLE auth_user (
    id SERIAL PRIMARY KEY,
    username VARCHAR(150) UNIQUE NOT NULL,
    email VARCHAR(254) UNIQUE NOT NULL,
    first_name VARCHAR(150),
    last_name VARCHAR(150),
    is_active BOOLEAN DEFAULT TRUE,
    date_joined TIMESTAMP DEFAULT NOW(),
    password VARCHAR(128) NOT NULL
);

-- User profile with subscription information
CREATE TABLE users_userprofile (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES auth_user(id) ON DELETE CASCADE,
    subscription_tier VARCHAR(20) DEFAULT 'free',
    subscription_expires TIMESTAMP NULL,
    api_key VARCHAR(64) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    monthly_search_limit INTEGER DEFAULT 100,
    monthly_api_limit INTEGER DEFAULT 0,
    email_verified BOOLEAN DEFAULT FALSE,
    verification_token VARCHAR(64) NULL
);

-- Usage tracking for rate limiting
CREATE TABLE users_apiusage (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES auth_user(id) ON DELETE CASCADE,
    endpoint VARCHAR(255),
    request_method VARCHAR(10),
    timestamp TIMESTAMP DEFAULT NOW(),
    response_status INTEGER,
    query_parameters JSONB,
    ip_address INET
);

-- Monthly usage summary for billing
CREATE TABLE users_monthlyusage (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES auth_user(id) ON DELETE CASCADE,
    month DATE NOT NULL,
    search_count INTEGER DEFAULT 0,
    api_call_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(user_id, month)
);
```

## 🔧 Django Implementation

### **User Profile Model**
```python
# File: api/users/models.py
from django.contrib.auth.models import User
from django.db import models
from django.utils.crypto import get_random_string
import uuid

class UserProfile(models.Model):
    SUBSCRIPTION_TIERS = [
        ('free', 'Free Tier'),
        ('pro', 'Pro Tier'),
        ('enterprise', 'Enterprise Tier'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    subscription_tier = models.CharField(
        max_length=20, 
        choices=SUBSCRIPTION_TIERS, 
        default='free'
    )
    subscription_expires = models.DateTimeField(null=True, blank=True)
    api_key = models.CharField(max_length=64, unique=True)
    monthly_search_limit = models.IntegerField(default=100)
    monthly_api_limit = models.IntegerField(default=0)
    email_verified = models.BooleanField(default=False)
    verification_token = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def save(self, *args, **kwargs):
        if not self.api_key:
            self.api_key = self.generate_api_key()
        super().save(*args, **kwargs)
    
    def generate_api_key(self):
        """Generate secure API key for user"""
        return f"gis_{uuid.uuid4().hex[:24]}"
    
    def get_monthly_usage(self, year, month):
        """Get usage statistics for a specific month"""
        usage, created = MonthlyUsage.objects.get_or_create(
            user=self.user,
            month=f"{year}-{month:02d}-01",
            defaults={'search_count': 0, 'api_call_count': 0}
        )
        return usage
    
    def has_exceeded_limits(self):
        """Check if user has exceeded their monthly limits"""
        from datetime import datetime
        now = datetime.now()
        usage = self.get_monthly_usage(now.year, now.month)
        
        return (
            usage.search_count >= self.monthly_search_limit or
            usage.api_call_count >= self.monthly_api_limit
        )
    
    @property
    def is_pro_user(self):
        return self.subscription_tier in ['pro', 'enterprise']

class APIUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=255)
    request_method = models.CharField(max_length=10)
    timestamp = models.DateTimeField(auto_now_add=True)
    response_status = models.IntegerField()
    query_parameters = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField()

class MonthlyUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    month = models.DateField()
    search_count = models.IntegerField(default=0)
    api_call_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'month']
```

### **Authentication Views**
```python
# File: api/users/views.py
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.utils.crypto import get_random_string
from .models import UserProfile
from .serializers import UserRegistrationSerializer, UserLoginSerializer
import logging

logger = logging.getLogger(__name__)

@api_view(['POST'])
@permission_classes([AllowAny])
def register_user(request):
    """
    User registration endpoint with email verification.
    
    Expected payload:
    {
        "username": "john_doe",
        "email": "john@example.com",
        "password": "secure_password",
        "first_name": "John",
        "last_name": "Doe"
    }
    """
    serializer = UserRegistrationSerializer(data=request.data)
    
    if serializer.is_valid():
        try:
            # Create user account
            user = User.objects.create_user(
                username=serializer.validated_data['username'],
                email=serializer.validated_data['email'],
                password=serializer.validated_data['password'],
                first_name=serializer.validated_data.get('first_name', ''),
                last_name=serializer.validated_data.get('last_name', ''),
                is_active=False  # Require email verification
            )
            
            # Create user profile with free tier
            profile = UserProfile.objects.create(
                user=user,
                subscription_tier='free',
                verification_token=get_random_string(32)
            )
            
            # Send verification email
            send_verification_email(user, profile.verification_token)
            
            logger.info(f"User registered: {user.email}")
            
            return Response({
                'message': 'Registration successful. Please check your email to verify your account.',
                'user_id': user.id,
                'email': user.email
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Registration error: {str(e)}")
            return Response({
                'error': 'Registration failed. Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([AllowAny])
def login_user(request):
    """
    User login endpoint with JWT token generation.
    
    Expected payload:
    {
        "username": "john_doe",
        "password": "secure_password"
    }
    """
    serializer = UserLoginSerializer(data=request.data)
    
    if serializer.is_valid():
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        # Authenticate user
        user = authenticate(username=username, password=password)
        
        if user and user.is_active:
            # Check email verification
            profile = UserProfile.objects.get(user=user)
            if not profile.email_verified:
                return Response({
                    'error': 'Email not verified. Please check your email.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            # Generate JWT tokens
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token
            
            # Log successful login
            logger.info(f"User logged in: {user.email}")
            
            return Response({
                'access_token': str(access_token),
                'refresh_token': str(refresh),
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'subscription_tier': profile.subscription_tier,
                    'api_key': profile.api_key
                }
            }, status=status.HTTP_200_OK)
        
        return Response({
            'error': 'Invalid credentials'
        }, status=status.HTTP_401_UNAUTHORIZED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def verify_email(request, token):
    """Email verification endpoint"""
    try:
        profile = UserProfile.objects.get(verification_token=token)
        profile.email_verified = True
        profile.verification_token = None
        profile.save()
        
        # Activate user account
        profile.user.is_active = True
        profile.user.save()
        
        logger.info(f"Email verified for user: {profile.user.email}")
        
        return Response({
            'message': 'Email verified successfully. You can now log in.'
        }, status=status.HTTP_200_OK)
        
    except UserProfile.DoesNotExist:
        return Response({
            'error': 'Invalid verification token'
        }, status=status.HTTP_400_BAD_REQUEST)

def send_verification_email(user, token):
    """Send email verification with secure token"""
    verification_url = f"https://your-domain.com/verify-email/{token}"
    
    send_mail(
        subject='Verify Your GIS Data Platform Account',
        message=f"""
        Hello {user.first_name or user.username},
        
        Thank you for registering with the GIS Data Platform!
        
        Please click the link below to verify your email address:
        {verification_url}
        
        This link will expire in 24 hours.
        
        If you didn't create this account, please ignore this email.
        
        Best regards,
        The GIS Data Platform Team
        """,
        from_email='noreply@gisdataplatform.com',
        recipient_list=[user.email],
        fail_silently=False
    )
```

### **JWT Authentication Middleware**
```python
# File: api/users/middleware.py
from django.http import JsonResponse
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
import logging

logger = logging.getLogger(__name__)

class JWTAuthenticationMiddleware:
    """Custom JWT authentication middleware with usage tracking"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt_auth = JWTAuthentication()

    def __call__(self, request):
        # Skip authentication for public endpoints
        if self.is_public_endpoint(request.path):
            return self.get_response(request)
        
        # Attempt JWT authentication
        try:
            auth_result = self.jwt_auth.authenticate(request)
            if auth_result:
                user, token = auth_result
                request.user = user
                
                # Track API usage
                self.track_api_usage(request, user)
                
        except (InvalidToken, TokenError) as e:
            logger.warning(f"JWT authentication failed: {str(e)}")
            return JsonResponse({
                'error': 'Invalid authentication token'
            }, status=401)
        
        response = self.get_response(request)
        return response
    
    def is_public_endpoint(self, path):
        """Define endpoints that don't require authentication"""
        public_paths = [
            '/api/auth/register/',
            '/api/auth/login/',
            '/api/auth/verify-email/',
            '/api/docs/',
            '/api/health/'
        ]
        return any(path.startswith(p) for p in public_paths)
    
    def track_api_usage(self, request, user):
        """Record API usage for rate limiting and billing"""
        from .models import APIUsage
        from datetime import datetime
        
        try:
            APIUsage.objects.create(
                user=user,
                endpoint=request.path,
                request_method=request.method,
                response_status=200,  # Will be updated in response
                query_parameters=dict(request.GET),
                ip_address=self.get_client_ip(request)
            )
        except Exception as e:
            logger.error(f"Failed to track API usage: {str(e)}")
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
```

## 🛡️ Security Implementation

### **Password Security**
```python
# File: api/users/utils.py
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
import re

def validate_password_strength(password):
    """
    Validate password meets security requirements:
    - At least 8 characters
    - Contains uppercase and lowercase letters
    - Contains at least one digit
    - Contains at least one special character
    """
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long")
    
    if not re.search(r'[A-Z]', password):
        raise ValidationError("Password must contain at least one uppercase letter")
    
    if not re.search(r'[a-z]', password):
        raise ValidationError("Password must contain at least one lowercase letter")
    
    if not re.search(r'\d', password):
        raise ValidationError("Password must contain at least one digit")
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        raise ValidationError("Password must contain at least one special character")
    
    return True

def hash_api_key(api_key):
    """Hash API keys for secure storage"""
    return make_password(api_key)

def verify_api_key(raw_key, hashed_key):
    """Verify API key against stored hash"""
    return check_password(raw_key, hashed_key)
```

### **Rate Limiting**
```python
# File: api/users/decorators.py
from functools import wraps
from django.http import JsonResponse
from django.core.cache import cache
from .models import UserProfile
import time

def rate_limit(requests_per_minute=60):
    """Rate limiting decorator for API endpoints"""
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return JsonResponse({'error': 'Authentication required'}, status=401)
            
            # Check user's subscription tier limits
            try:
                profile = UserProfile.objects.get(user=request.user)
                if profile.has_exceeded_limits():
                    return JsonResponse({
                        'error': 'Monthly usage limit exceeded. Please upgrade your plan.',
                        'upgrade_url': '/pricing/'
                    }, status=429)
                
            except UserProfile.DoesNotExist:
                return JsonResponse({'error': 'User profile not found'}, status=400)
            
            # Redis-based rate limiting
            user_id = request.user.id
            cache_key = f"rate_limit:{user_id}:{int(time.time() // 60)}"
            
            current_requests = cache.get(cache_key, 0)
            if current_requests >= requests_per_minute:
                return JsonResponse({
                    'error': f'Rate limit exceeded. Maximum {requests_per_minute} requests per minute.',
                    'retry_after': 60
                }, status=429)
            
            # Increment counter
            cache.set(cache_key, current_requests + 1, 60)
            
            return func(request, *args, **kwargs)
        return wrapper
    return decorator
```

## 🔗 Frontend Integration

### **Authentication Context**
```jsx
// File: frontend/src/contexts/AuthContext.js
import React, { createContext, useContext, useReducer, useEffect } from 'react';
import axios from 'axios';

const AuthContext = createContext();

const authReducer = (state, action) => {
  switch (action.type) {
    case 'LOGIN_SUCCESS':
      return {
        ...state,
        isAuthenticated: true,
        user: action.payload.user,
        token: action.payload.access_token,
        loading: false
      };
    case 'LOGOUT':
      return {
        ...state,
        isAuthenticated: false,
        user: null,
        token: null,
        loading: false
      };
    case 'SET_LOADING':
      return { ...state, loading: action.payload };
    default:
      return state;
  }
};

export const AuthProvider = ({ children }) => {
  const [state, dispatch] = useReducer(authReducer, {
    isAuthenticated: false,
    user: null,
    token: null,
    loading: true
  });

  // Set up axios interceptor for authentication
  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      // Verify token validity
      verifyToken(token);
    } else {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, []);

  const login = async (username, password) => {
    try {
      const response = await axios.post('/api/auth/login/', {
        username,
        password
      });

      const { access_token, user } = response.data;
      
      localStorage.setItem('access_token', access_token);
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      
      dispatch({ 
        type: 'LOGIN_SUCCESS', 
        payload: { access_token, user } 
      });

      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.error || 'Login failed' 
      };
    }
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    delete axios.defaults.headers.common['Authorization'];
    dispatch({ type: 'LOGOUT' });
  };

  const register = async (userData) => {
    try {
      const response = await axios.post('/api/auth/register/', userData);
      return { success: true, message: response.data.message };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.error || 'Registration failed' 
      };
    }
  };

  return (
    <AuthContext.Provider value={{
      ...state,
      login,
      logout,
      register
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
};
```

This authentication system provides a secure foundation for the freemium business model with proper user management, JWT tokens, and usage tracking.