from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import RetrieveUpdateAPIView, ListAPIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.models import User
from django.contrib.auth import login
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
<<<<<<< HEAD
=======
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
>>>>>>> origin/main
from datetime import datetime, timedelta
import logging

from .models import UserProfile, APIUsage, MonthlyUsage
from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer, UserProfileSerializer,
    UserProfileUpdateSerializer, MonthlyUsageSerializer, APIUsageSerializer,
    EmailVerificationSerializer, PasswordResetRequestSerializer, PasswordResetSerializer
)

logger = logging.getLogger(__name__)

<<<<<<< HEAD
=======

class CSRFTokenView(APIView):
    """CSRF token endpoint for frontend authentication"""
    permission_classes = [permissions.AllowAny]
    
    def get(self, request):
        csrf_token = get_token(request)
        return Response({'csrf_token': csrf_token})


>>>>>>> origin/main
class UserRegistrationView(APIView):
    """User registration endpoint"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # Send verification email
            try:
                self.send_verification_email(user)
                logger.info(f"User registered: {user.username}")
                
                return Response({
                    'message': 'Registration successful. Please check your email to verify your account.',
                    'user_id': user.id
                }, status=status.HTTP_201_CREATED)
                
            except Exception as e:
                logger.error(f"Failed to send verification email: {str(e)}")
                return Response({
                    'message': 'Registration successful but email verification failed. Please contact support.',
                    'user_id': user.id
                }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_verification_email(self, user):
        """Send email verification link"""
        verification_url = f"{settings.FRONTEND_URL}/verify-email/{user.profile.verification_token}"
        
        send_mail(
            subject='Verify your WhatsWhere account',
            message=f'''
            Welcome to WhatsWhere!
            
            Please verify your email address by clicking the link below:
            {verification_url}
            
            This link will expire in 24 hours.
            
            If you didn't create this account, please ignore this email.
            ''',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False
        )

class UserLoginView(APIView):
<<<<<<< HEAD
    """User login endpoint with JWT token generation"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
=======
    """User login endpoint with cookie-based JWT tokens and account lockout"""
    permission_classes = [permissions.AllowAny]
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip
    
    def post(self, request):
        from .models import AuditLog
        
        ip_address = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
>>>>>>> origin/main
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
<<<<<<< HEAD
=======
            # Check if account is locked
            if user.profile.is_account_locked():
                AuditLog.log_event(
                    action='login_failed',
                    ip_address=ip_address,
                    user=user,
                    user_agent=user_agent,
                    details={'reason': 'Account locked'},
                    success=False
                )
                return Response({
                    'error': 'Account temporarily locked due to multiple failed login attempts'
                }, status=status.HTTP_423_LOCKED)
            
>>>>>>> origin/main
            # Generate JWT tokens
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token
            
<<<<<<< HEAD
=======
            # Reset failed login attempts on successful login
            user.profile.reset_failed_attempts()
            
>>>>>>> origin/main
            # Update last login
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])
            
<<<<<<< HEAD
            logger.info(f"User logged in: {user.username}")
            
            return Response({
                'access': str(access_token),
                'refresh': str(refresh),
                'user': UserProfileSerializer(user.profile).data
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
=======
            # Create response and set httpOnly cookies
            response = Response({
                'user': UserProfileSerializer(user.profile).data,
                'message': 'Login successful'
            })
            
            # Set secure cookies for tokens
            response.set_cookie(
                settings.SIMPLE_JWT['ACCESS_TOKEN_COOKIE_NAME'],
                str(access_token),
                max_age=settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds(),
                httponly=settings.SIMPLE_JWT['COOKIE_HTTP_ONLY'],
                secure=settings.SIMPLE_JWT['COOKIE_SECURE'],
                samesite=settings.SIMPLE_JWT['COOKIE_SAME_SITE']
            )
            
            response.set_cookie(
                settings.SIMPLE_JWT['REFRESH_TOKEN_COOKIE_NAME'],
                str(refresh),
                max_age=settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds(),
                httponly=settings.SIMPLE_JWT['COOKIE_HTTP_ONLY'],
                secure=settings.SIMPLE_JWT['COOKIE_SECURE'],
                samesite=settings.SIMPLE_JWT['COOKIE_SAME_SITE']
            )
            
            # Log successful login
            AuditLog.log_event(
                action='login',
                ip_address=ip_address,
                user=user,
                user_agent=user_agent,
                details={'method': 'password'},
                success=True
            )
            
            logger.info(f"User logged in: {user.username} from {ip_address}")
            return response
        
        else:
            # Handle failed login attempt
            username = request.data.get('username')
            if username:
                try:
                    from django.contrib.auth.models import User
                    user = User.objects.get(username=username)
                    user.profile.record_failed_login(ip_address)
                    
                    AuditLog.log_event(
                        action='login_failed',
                        ip_address=ip_address,
                        user=user,
                        user_agent=user_agent,
                        details={'reason': 'Invalid credentials', 'attempts': user.profile.failed_login_attempts},
                        success=False
                    )
                    
                    logger.warning(f"Failed login attempt for {username} from {ip_address}")
                    
                except User.DoesNotExist:
                    # Log failed attempt for non-existent user
                    AuditLog.log_event(
                        action='login_failed',
                        ip_address=ip_address,
                        user_agent=user_agent,
                        details={'reason': 'Invalid username', 'attempted_username': username},
                        success=False
                    )
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserLogoutView(APIView):
    """User logout endpoint with cookie clearing and audit logging"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip
    
    def post(self, request):
        from .models import AuditLog
        
        ip_address = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Log logout event
        AuditLog.log_event(
            action='logout',
            ip_address=ip_address,
            user=request.user,
            user_agent=user_agent,
            details={'method': 'manual'},
            success=True
        )
        
        # Create response and clear cookies
        response = Response({'message': 'Logout successful'})
        
        response.delete_cookie(
            settings.SIMPLE_JWT['ACCESS_TOKEN_COOKIE_NAME'],
            samesite=settings.SIMPLE_JWT['COOKIE_SAME_SITE']
        )
        
        response.delete_cookie(
            settings.SIMPLE_JWT['REFRESH_TOKEN_COOKIE_NAME'],
            samesite=settings.SIMPLE_JWT['COOKIE_SAME_SITE']
        )
        
        logger.info(f"User logged out: {request.user.username} from {ip_address}")
        return response

>>>>>>> origin/main

class EmailVerificationView(APIView):
    """Email verification endpoint"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = EmailVerificationSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['token']
            
            try:
                profile = UserProfile.objects.get(verification_token=token)
                
                if profile.verify_email(token):
                    logger.info(f"Email verified for user: {profile.user.username}")
                    return Response({
                        'message': 'Email verified successfully. You can now log in.'
                    })
                else:
                    return Response({
                        'error': 'Invalid or expired verification token'
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
            except UserProfile.DoesNotExist:
                return Response({
                    'error': 'Invalid verification token'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class UserProfileView(RetrieveUpdateAPIView):
    """User profile view and update endpoint"""
    serializer_class = UserProfileSerializer
<<<<<<< HEAD
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        return self.request.user.profile
=======
    permission_classes = [permissions.AllowAny]  # Allow anonymous access for profile checks
    
    def get_object(self):
        if self.request.user.is_authenticated:
            return self.request.user.profile
        return None
>>>>>>> origin/main
    
    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return UserProfileUpdateSerializer
        return UserProfileSerializer
<<<<<<< HEAD
=======
    
    def get(self, request, *args, **kwargs):
        """Handle GET requests, returning appropriate response for anonymous users"""
        if not request.user.is_authenticated:
            return Response({
                'authenticated': False,
                'message': 'User not authenticated'
            }, status=status.HTTP_200_OK)
        
        # For authenticated users, return normal profile data
        return super().get(request, *args, **kwargs)
    
    def patch(self, request, *args, **kwargs):
        """Require authentication for profile updates"""
        if not request.user.is_authenticated:
            return Response({
                'error': 'Authentication required for profile updates'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        return super().patch(request, *args, **kwargs)
>>>>>>> origin/main

class UserUsageStatsView(APIView):
    """User usage statistics endpoint"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        profile = user.profile
        
        # Get current month usage
        current_usage = profile.get_monthly_usage()
        
        # Get usage history (last 12 months)
        twelve_months_ago = datetime.now().replace(day=1) - timedelta(days=365)
        usage_history = MonthlyUsage.objects.filter(
            user=user,
            month__gte=twelve_months_ago
        ).order_by('-month')
        
        # Calculate usage percentages
        search_percentage = profile.get_usage_percentage('search')
        api_percentage = profile.get_usage_percentage('api')
        
        return Response({
            'current_usage': MonthlyUsageSerializer(current_usage).data,
            'usage_history': MonthlyUsageSerializer(usage_history, many=True).data,
            'usage_percentages': {
                'search': search_percentage,
                'api': api_percentage
            },
            'limits': {
                'search_limit': profile.monthly_search_limit,
                'api_limit': profile.monthly_api_limit
            },
            'exceeded_limits': profile.has_exceeded_limits()
        })

class UserAPIUsageView(ListAPIView):
    """User API usage logs endpoint"""
    serializer_class = APIUsageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        queryset = APIUsage.objects.filter(user=user).order_by('-timestamp')
        
        # Filter by date range if provided
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if start_date:
            queryset = queryset.filter(timestamp__gte=start_date)
        if end_date:
            queryset = queryset.filter(timestamp__lte=end_date)
        
        return queryset[:100]  # Limit to last 100 records

class PasswordResetRequestView(APIView):
    """Request password reset endpoint"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            try:
                user = User.objects.get(email=email)
                token = user.profile.generate_verification_token()
                
                # Send password reset email
                self.send_password_reset_email(user, token)
                
                return Response({
                    'message': 'Password reset email sent. Please check your inbox.'
                })
                
            except User.DoesNotExist:
                # Don't reveal if email exists or not for security
                return Response({
                    'message': 'If an account with this email exists, a password reset link has been sent.'
                })
            except Exception as e:
                logger.error(f"Password reset email failed: {str(e)}")
                return Response({
                    'error': 'Failed to send password reset email. Please try again.'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_password_reset_email(self, user, token):
        """Send password reset email"""
        reset_url = f"{settings.FRONTEND_URL}/reset-password/{token}"
        
        send_mail(
            subject='WhatsWhere Password Reset',
            message=f'''
            A password reset has been requested for your WhatsWhere account.
            
            Click the link below to reset your password:
            {reset_url}
            
            This link will expire in 24 hours.
            
            If you didn't request this reset, please ignore this email.
            ''',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False
        )

class PasswordResetView(APIView):
    """Password reset with token endpoint"""
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['token']
            password = serializer.validated_data['password']
            
            try:
                profile = UserProfile.objects.get(
                    verification_token=token,
                    verification_expires__gte=timezone.now()
                )
                
                # Reset password
                user = profile.user
                user.set_password(password)
                user.save()
                
                # Clear verification token
                profile.verification_token = None
                profile.verification_expires = None
                profile.save(update_fields=['verification_token', 'verification_expires'])
                
                logger.info(f"Password reset for user: {user.username}")
                
                return Response({
                    'message': 'Password reset successfully. You can now log in with your new password.'
                })
                
            except UserProfile.DoesNotExist:
                return Response({
                    'error': 'Invalid or expired reset token'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def refresh_api_key(request):
    """Regenerate user's API key"""
    profile = request.user.profile
    old_key = profile.api_key
    
    # Generate new API key
    profile.api_key = profile.generate_api_key()
    profile.save(update_fields=['api_key'])
    
    logger.info(f"API key refreshed for user: {request.user.username}")
    
    return Response({
        'message': 'API key refreshed successfully',
        'new_api_key': profile.api_key
    })

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
<<<<<<< HEAD
=======
def update_theme_preference(request):
    """Update user's theme preference"""
    theme = request.data.get('theme')
    
    if not theme:
        return Response({
            'error': 'Theme is required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate theme choice
    valid_themes = [choice[0] for choice in UserProfile.THEME_CHOICES]
    if theme not in valid_themes:
        return Response({
            'error': f'Invalid theme. Must be one of: {", ".join(valid_themes)}'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    profile = request.user.profile
    
    # Check if user can access stealth mode
    if theme == 'stealth' and not profile.can_use_stealth_mode:
        return Response({
            'error': 'Stealth mode is only available to premium members',
            'requires_premium': True,
            'current_tier': profile.subscription_tier
        }, status=status.HTTP_403_FORBIDDEN)
    
    # Update theme preference
    profile.theme_preference = theme
    profile.save(update_fields=['theme_preference'])
    
    logger.info(f"Theme preference updated for user {request.user.username}: {theme}")
    
    return Response({
        'message': 'Theme preference updated successfully',
        'theme': theme,
        'is_premium': profile.is_premium
    })

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
>>>>>>> origin/main
def resend_verification_email(request):
    """Resend email verification"""
    user = request.user
    
    if user.profile.email_verified:
        return Response({
            'message': 'Email is already verified'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Generate new token if expired
        if (not user.profile.verification_token or 
            not user.profile.verification_expires or 
            timezone.now() >= user.profile.verification_expires):
            user.profile.generate_verification_token()
        
        # Resend email
        registration_view = UserRegistrationView()
        registration_view.send_verification_email(user)
        
        return Response({
            'message': 'Verification email sent successfully'
        })
        
    except Exception as e:
        logger.error(f"Failed to resend verification email: {str(e)}")
        return Response({
            'error': 'Failed to send verification email'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)