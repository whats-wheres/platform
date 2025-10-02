from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from .models import UserProfile, APIUsage, MonthlyUsage

class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""
    password = serializers.CharField(
        write_only=True, 
        min_length=8,
        validators=[validate_password]
    )
    password_confirm = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password', 'password_confirm')
        extra_kwargs = {
            'email': {'required': True},
            'first_name': {'required': True},
            'last_name': {'required': True}
        }
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError("Passwords don't match")
        return attrs
    
    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email already registered")
        return value
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        
        user = User.objects.create_user(
            is_active=False,  # Require email verification
            **validated_data
        )
        user.set_password(password)
        user.save()
        
        # Generate verification token
        user.profile.generate_verification_token()
        
        return user

class UserLoginSerializer(serializers.Serializer):
    """Serializer for user login"""
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')
        
        if username and password:
            user = authenticate(username=username, password=password)
            
            if not user:
                raise serializers.ValidationError('Invalid credentials')
            
            if not user.is_active:
                raise serializers.ValidationError('Account not activated')
            
            attrs['user'] = user
            return attrs
        
        raise serializers.ValidationError('Username and password required')

class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile data"""
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    subscription_tier_display = serializers.CharField(source='get_subscription_tier_display', read_only=True)
<<<<<<< HEAD
=======
    theme_preference_display = serializers.CharField(source='get_theme_preference_display', read_only=True)
    is_premium = serializers.BooleanField(read_only=True)
    can_use_stealth_mode = serializers.BooleanField(read_only=True)
>>>>>>> origin/main
    
    class Meta:
        model = UserProfile
        fields = (
            'username', 'email', 'first_name', 'last_name',
            'subscription_tier', 'subscription_tier_display', 'subscription_expires',
            'api_key', 'monthly_search_limit', 'monthly_api_limit',
            'email_verified', 'created_at', 'updated_at',
<<<<<<< HEAD
=======
            'theme_preference', 'theme_preference_display',
            'is_premium', 'can_use_stealth_mode',
>>>>>>> origin/main
            'is_pro_user', 'has_api_access', 'subscription_active'
        )
        read_only_fields = (
            'api_key', 'monthly_search_limit', 'monthly_api_limit',
            'email_verified', 'created_at', 'updated_at',
<<<<<<< HEAD
=======
            'is_premium', 'can_use_stealth_mode',
>>>>>>> origin/main
            'is_pro_user', 'has_api_access', 'subscription_active'
        )

class UserProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user profile and basic user info"""
    first_name = serializers.CharField(source='user.first_name')
    last_name = serializers.CharField(source='user.last_name')
    
    class Meta:
        model = UserProfile
        fields = ('first_name', 'last_name')
    
    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', {})
        
        # Update User fields
        user = instance.user
        for attr, value in user_data.items():
            setattr(user, attr, value)
        user.save()
        
        # Update UserProfile fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        return instance

class MonthlyUsageSerializer(serializers.ModelSerializer):
    """Serializer for monthly usage data"""
    month_display = serializers.SerializerMethodField()
    search_percentage = serializers.SerializerMethodField()
    api_percentage = serializers.SerializerMethodField()
    
    class Meta:
        model = MonthlyUsage
        fields = (
            'month', 'month_display', 'search_count', 'api_call_count', 
            'export_count', 'overage_charges', 'search_percentage', 
            'api_percentage', 'last_updated'
        )
    
    def get_month_display(self, obj):
        return obj.month.strftime('%B %Y')
    
    def get_search_percentage(self, obj):
        return obj.user.profile.get_usage_percentage('search')
    
    def get_api_percentage(self, obj):
        return obj.user.profile.get_usage_percentage('api')

class APIUsageSerializer(serializers.ModelSerializer):
    """Serializer for API usage logs"""
    timestamp_display = serializers.SerializerMethodField()
    
    class Meta:
        model = APIUsage
        fields = (
            'endpoint', 'request_method', 'timestamp', 'timestamp_display',
            'response_status', 'query_parameters', 'ip_address', 'response_time_ms'
        )
    
    def get_timestamp_display(self, obj):
        return obj.timestamp.strftime('%Y-%m-%d %H:%M:%S')

class EmailVerificationSerializer(serializers.Serializer):
    """Serializer for email verification"""
    token = serializers.CharField(max_length=64)
    
    def validate_token(self, value):
        if not value:
            raise serializers.ValidationError("Verification token required")
        return value

class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer for password reset request"""
    email = serializers.EmailField()
    
    def validate_email(self, value):
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError("No account found with this email")
        return value

class PasswordResetSerializer(serializers.Serializer):
    """Serializer for password reset with token"""
    token = serializers.CharField(max_length=64)
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        validators=[validate_password]
    )
    password_confirm = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError("Passwords don't match")
        return attrs