# Feedback System Implementation Plan

## Overview
This document provides a comprehensive step-by-step guide to implement a production-ready feedback system for the What's Where platform, including Google Workspace email integration, database storage, and proper theming.

## Phase 1: Google Workspace Setup

### Step 1: Enable 2-Factor Authentication
1. Go to https://myaccount.google.com/security
2. Click on "2-Step Verification"
3. Follow the prompts to enable 2FA (use phone number or authenticator app)
4. **Important**: 2FA must be enabled before creating app passwords

### Step 2: Generate App Password
1. Go to https://myaccount.google.com/apppasswords
2. Select app: "Mail"
3. Select device: "Other (Custom name)"
4. Enter name: "WhatsWhere Feedback System"
5. Click "Generate"
6. **Save the 16-character password** (shown without spaces)
7. Note: You won't be able to see this password again

### Step 3: Verify SMTP Settings
```
SMTP Server: smtp.gmail.com
Port: 587 (TLS) or 465 (SSL)
Username: your-email@yourdomain.com
Password: [16-character app password from Step 2]
```

### Important Notes:
- Google Workspace Starter allows 2,000 emails/day
- App passwords will be deprecated January 2025 - plan migration to OAuth2
- Consider implementing OAuth2 now for longer-term solution

## Phase 2: Backend Implementation

### Step 1: Create Django Feedback App

```bash
# Run inside the API container
docker exec -it gis_data_platform-api-1 bash
cd /app
python manage.py startapp feedback
```

### Step 2: Create Models
Create `api/feedback/models.py`:

```python
"""
Feedback models for user feedback and feature requests.
"""
from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import EmailValidator, MinLengthValidator
from core.models import BaseModel

User = get_user_model()


class FeedbackCategory(models.TextChoices):
    """Enumeration of feedback categories."""
    BUG = 'bug', 'Bug Report'
    FEATURE = 'feature', 'Feature Request'
    DATA_REQUEST = 'data_request', 'Data Source Request'
    IMPROVEMENT = 'improvement', 'Improvement Suggestion'
    OTHER = 'other', 'Other'


class FeedbackStatus(models.TextChoices):
    """Enumeration of feedback statuses."""
    PENDING = 'pending', 'Pending Review'
    ACKNOWLEDGED = 'acknowledged', 'Acknowledged'
    IN_PROGRESS = 'in_progress', 'In Progress'
    RESOLVED = 'resolved', 'Resolved'
    DECLINED = 'declined', 'Declined'


class Feedback(BaseModel):
    """
    Model for storing user feedback and feature requests.
    Inherits from BaseModel for standard fields and soft delete.
    """
    # User information
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='feedback_submissions',
        help_text='Authenticated user who submitted feedback'
    )
    
    # Contact information (for anonymous users or additional contact)
    name = models.CharField(
        max_length=100,
        validators=[MinLengthValidator(2)],
        help_text='Name of the person submitting feedback'
    )
    
    email = models.EmailField(
        validators=[EmailValidator()],
        help_text='Contact email for follow-up'
    )
    
    # Feedback content
    category = models.CharField(
        max_length=20,
        choices=FeedbackCategory.choices,
        default=FeedbackCategory.OTHER,
        db_index=True,
        help_text='Type of feedback'
    )
    
    subject = models.CharField(
        max_length=200,
        validators=[MinLengthValidator(5)],
        help_text='Brief summary of feedback'
    )
    
    message = models.TextField(
        validators=[MinLengthValidator(20)],
        help_text='Detailed feedback message'
    )
    
    # For data requests specifically
    data_source_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text='URL of requested data source'
    )
    
    data_source_description = models.TextField(
        blank=True,
        null=True,
        help_text='Description of requested data source'
    )
    
    # Status tracking
    status = models.CharField(
        max_length=20,
        choices=FeedbackStatus.choices,
        default=FeedbackStatus.PENDING,
        db_index=True,
        help_text='Current status of feedback'
    )
    
    # Admin notes
    admin_notes = models.TextField(
        blank=True,
        null=True,
        help_text='Internal notes from administrators'
    )
    
    # Tracking
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='IP address of submitter for spam prevention'
    )
    
    user_agent = models.TextField(
        blank=True,
        null=True,
        help_text='Browser user agent for debugging'
    )
    
    # Email notification tracking
    notification_sent = models.BooleanField(
        default=False,
        help_text='Whether email notification was sent'
    )
    
    notification_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When email notification was sent'
    )

    class Meta:
        db_table = 'feedback'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at', 'status']),
            models.Index(fields=['category', '-created_at']),
            models.Index(fields=['user', '-created_at']),
        ]
        verbose_name = 'Feedback'
        verbose_name_plural = 'Feedback Submissions'

    def __str__(self):
        return f"{self.category}: {self.subject} ({self.created_at.date()})"

    def save(self, *args, **kwargs):
        """Override save to handle user email population."""
        # If user is provided but email is not, use user's email
        if self.user and not self.email:
            self.email = self.user.email
        super().save(*args, **kwargs)
```

### Step 3: Create Serializers
Create `api/feedback/serializers.py`:

```python
"""
Serializers for feedback API endpoints.
"""
import hashlib
import json
from datetime import datetime, timedelta
from django.core.cache import cache
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError, Throttled
from .models import Feedback, FeedbackCategory


class FeedbackSerializer(serializers.ModelSerializer):
    """
    Serializer for feedback submissions with spam prevention.
    """
    # Make user read-only (set in view)
    user = serializers.PrimaryKeyRelatedField(read_only=True)
    
    # Add write-only field for captcha if implementing
    # captcha_token = serializers.CharField(write_only=True, required=False)
    
    class Meta:
        model = Feedback
        fields = [
            'id', 'user', 'name', 'email', 'category', 'subject', 
            'message', 'data_source_url', 'data_source_description',
            'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'status', 'created_at', 'updated_at']
        extra_kwargs = {
            'name': {'required': True, 'min_length': 2, 'max_length': 100},
            'email': {'required': True},
            'subject': {'required': True, 'min_length': 5, 'max_length': 200},
            'message': {'required': True, 'min_length': 20},
            'data_source_url': {'required': False, 'allow_blank': True},
            'data_source_description': {'required': False, 'allow_blank': True},
        }
    
    def validate_category(self, value):
        """Validate category is in allowed choices."""
        if value not in [choice[0] for choice in FeedbackCategory.choices]:
            raise ValidationError(f"Invalid category. Must be one of: {', '.join([c[0] for c in FeedbackCategory.choices])}")
        return value
    
    def validate_message(self, value):
        """Validate message content for spam patterns."""
        # Check for excessive URLs
        url_count = value.lower().count('http://') + value.lower().count('https://')
        if url_count > 3:
            raise ValidationError("Message contains too many URLs")
        
        # Check for spam keywords (basic list - extend as needed)
        spam_keywords = [
            'viagra', 'cialis', 'casino', 'lottery', 'winner',
            'click here now', 'limited time offer', 'act now'
        ]
        message_lower = value.lower()
        for keyword in spam_keywords:
            if keyword in message_lower:
                raise ValidationError("Message contains prohibited content")
        
        # Check for excessive caps (more than 50% caps)
        if len(value) > 10:
            caps_ratio = sum(1 for c in value if c.isupper()) / len(value)
            if caps_ratio > 0.5:
                raise ValidationError("Please don't use excessive capitalisation")
        
        return value
    
    def validate(self, attrs):
        """
        Perform cross-field validation and rate limiting.
        """
        request = self.context.get('request')
        if not request:
            return attrs
        
        # Rate limiting by IP
        ip_address = self.get_client_ip(request)
        if ip_address:
            # Create rate limit key
            rate_key = f"feedback_rate:{ip_address}"
            
            # Check submissions in last hour
            submissions = cache.get(rate_key, 0)
            if submissions >= 5:  # Max 5 submissions per hour
                raise Throttled(detail="Too many submissions. Please try again later.")
            
            # Increment counter
            cache.set(rate_key, submissions + 1, 3600)  # 1 hour TTL
        
        # Browser fingerprinting for additional spam prevention
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        if user_agent:
            # Create fingerprint from IP + User Agent
            fingerprint = hashlib.md5(
                f"{ip_address}:{user_agent}".encode()
            ).hexdigest()
            
            # Check for rapid submissions from same fingerprint
            fingerprint_key = f"feedback_fingerprint:{fingerprint}"
            last_submission = cache.get(fingerprint_key)
            if last_submission:
                time_since = timezone.now() - last_submission
                if time_since < timedelta(minutes=2):  # Min 2 minutes between submissions
                    raise Throttled(detail="Please wait before submitting again.")
            
            cache.set(fingerprint_key, timezone.now(), 7200)  # 2 hour TTL
        
        # Validate data request fields
        if attrs.get('category') == FeedbackCategory.DATA_REQUEST:
            if not attrs.get('data_source_url') and not attrs.get('data_source_description'):
                raise ValidationError({
                    'data_source_url': 'Please provide either a URL or description for the data source request.'
                })
        
        return attrs
    
    def get_client_ip(self, request):
        """Extract client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def create(self, validated_data):
        """Create feedback with additional metadata."""
        request = self.context.get('request')
        if request:
            # Add metadata
            validated_data['ip_address'] = self.get_client_ip(request)
            validated_data['user_agent'] = request.META.get('HTTP_USER_AGENT', '')[:500]
            
            # Add authenticated user if available
            if request.user and request.user.is_authenticated:
                validated_data['user'] = request.user
                # Use user's email if not provided
                if not validated_data.get('email'):
                    validated_data['email'] = request.user.email
        
        return super().create(validated_data)


class FeedbackListSerializer(serializers.ModelSerializer):
    """
    Simplified serializer for listing feedback (admin use).
    """
    user_email = serializers.EmailField(source='user.email', read_only=True)
    
    class Meta:
        model = Feedback
        fields = [
            'id', 'user', 'user_email', 'name', 'email', 'category',
            'subject', 'status', 'created_at'
        ]
        read_only_fields = fields
```

### Step 4: Create Views
Create `api/feedback/views.py`:

```python
"""
Views for feedback API endpoints.
"""
import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from .models import Feedback
from .serializers import FeedbackSerializer

logger = logging.getLogger(__name__)


class FeedbackAnonThrottle(AnonRateThrottle):
    """Custom throttle for anonymous feedback submissions."""
    rate = '10/hour'


class FeedbackUserThrottle(UserRateThrottle):
    """Custom throttle for authenticated feedback submissions."""
    rate = '20/hour'


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([FeedbackAnonThrottle, FeedbackUserThrottle])
def submit_feedback(request):
    """
    Submit feedback from users.
    
    This endpoint:
    1. Validates the feedback data
    2. Saves to database
    3. Sends email notification to administrators
    4. Returns confirmation to user
    """
    serializer = FeedbackSerializer(data=request.data, context={'request': request})
    
    if not serializer.is_valid():
        return Response(
            {'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Save feedback to database
    feedback = serializer.save()
    
    # Send email notification (async in production)
    try:
        send_feedback_notification(feedback)
        feedback.notification_sent = True
        feedback.notification_sent_at = timezone.now()
        feedback.save(update_fields=['notification_sent', 'notification_sent_at'])
    except Exception as e:
        # Log error but don't fail the request
        logger.error(f"Failed to send feedback notification: {str(e)}")
        # In production, you might want to retry this with Celery
    
    # Return success response
    return Response({
        'message': 'Thank you for your feedback! We\'ll review it shortly.',
        'feedback_id': feedback.id,
        'category': feedback.category,
        'status': feedback.status
    }, status=status.HTTP_201_CREATED)


def send_feedback_notification(feedback):
    """
    Send email notification for new feedback submission.
    
    Args:
        feedback: Feedback instance
    """
    # Prepare context for email template
    context = {
        'feedback': feedback,
        'admin_url': f"{settings.FRONTEND_URL}/admin/feedback/{feedback.id}/",
        'submitted_at': feedback.created_at.strftime('%Y-%m-%d %H:%M:%S UTC'),
        'user_type': 'Authenticated' if feedback.user else 'Anonymous'
    }
    
    # Render email templates
    subject = f"[WhatsWhere Feedback] {feedback.get_category_display()}: {feedback.subject}"
    text_content = render_to_string('feedback/email_notification.txt', context)
    html_content = render_to_string('feedback/email_notification.html', context)
    
    # Create email
    email = EmailMultiAlternatives(
        subject=subject,
        body=text_content,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[settings.FEEDBACK_EMAIL],  # Admin email
        reply_to=[feedback.email]  # User's email for easy reply
    )
    
    # Attach HTML version
    email.attach_alternative(html_content, "text/html")
    
    # Send email
    email.send(fail_silently=False)
    
    logger.info(f"Feedback notification sent for ID: {feedback.id}")


@api_view(['GET'])
@permission_classes([AllowAny])
def feedback_categories(request):
    """
    Get available feedback categories.
    
    Returns list of categories for frontend dropdown.
    """
    from .models import FeedbackCategory
    
    categories = [
        {'value': choice[0], 'label': choice[1]}
        for choice in FeedbackCategory.choices
    ]
    
    return Response({'categories': categories})
```

### Step 5: Create URL Configuration
Create `api/feedback/urls.py`:

```python
"""
URL configuration for feedback endpoints.
"""
from django.urls import path
from . import views

app_name = 'feedback'

urlpatterns = [
    path('submit/', views.submit_feedback, name='submit'),
    path('categories/', views.feedback_categories, name='categories'),
]
```

### Step 6: Create Email Templates

Create `api/feedback/templates/feedback/email_notification.txt`:
```text
New Feedback Received on WhatsWhere

Category: {{ feedback.get_category_display }}
Status: {{ feedback.get_status_display }}

From: {{ feedback.name }} ({{ feedback.email }})
User Type: {{ user_type }}
Submitted: {{ submitted_at }}

Subject: {{ feedback.subject }}

Message:
{{ feedback.message }}

{% if feedback.data_source_url %}
Requested Data Source URL:
{{ feedback.data_source_url }}
{% endif %}

{% if feedback.data_source_description %}
Data Source Description:
{{ feedback.data_source_description }}
{% endif %}

---
View in admin panel: {{ admin_url }}

IP Address: {{ feedback.ip_address|default:"Not recorded" }}
User Agent: {{ feedback.user_agent|default:"Not recorded" }}
```

Create `api/feedback/templates/feedback/email_notification.html`:
```html
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #2563eb; color: white; padding: 20px; border-radius: 5px 5px 0 0; }
        .content { background: #f7f7f7; padding: 20px; border: 1px solid #ddd; border-top: none; }
        .field { margin-bottom: 15px; }
        .label { font-weight: bold; color: #555; }
        .value { margin-top: 5px; }
        .message-box { background: white; padding: 15px; border-left: 4px solid #2563eb; margin: 15px 0; }
        .footer { margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #666; }
        .button { display: inline-block; padding: 10px 20px; background: #2563eb; color: white; text-decoration: none; border-radius: 3px; margin-top: 10px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>New Feedback Received</h2>
            <p style="margin: 0;">WhatsWhere Platform</p>
        </div>
        
        <div class="content">
            <div class="field">
                <span class="label">Category:</span>
                <span class="value">{{ feedback.get_category_display }}</span>
            </div>
            
            <div class="field">
                <span class="label">From:</span>
                <span class="value">{{ feedback.name }} &lt;{{ feedback.email }}&gt;</span>
            </div>
            
            <div class="field">
                <span class="label">User Type:</span>
                <span class="value">{{ user_type }}</span>
            </div>
            
            <div class="field">
                <span class="label">Submitted:</span>
                <span class="value">{{ submitted_at }}</span>
            </div>
            
            <div class="field">
                <span class="label">Subject:</span>
                <div class="value"><strong>{{ feedback.subject }}</strong></div>
            </div>
            
            <div class="message-box">
                <div class="label">Message:</div>
                <div class="value">{{ feedback.message|linebreaksbr }}</div>
            </div>
            
            {% if feedback.data_source_url %}
            <div class="field">
                <span class="label">Requested Data Source:</span>
                <div class="value">
                    <a href="{{ feedback.data_source_url }}">{{ feedback.data_source_url }}</a>
                </div>
            </div>
            {% endif %}
            
            {% if feedback.data_source_description %}
            <div class="field">
                <span class="label">Data Source Description:</span>
                <div class="value">{{ feedback.data_source_description|linebreaksbr }}</div>
            </div>
            {% endif %}
            
            <a href="{{ admin_url }}" class="button">View in Admin Panel</a>
            
            <div class="footer">
                <p><strong>Debug Information:</strong></p>
                <p>IP Address: {{ feedback.ip_address|default:"Not recorded" }}<br>
                User Agent: {{ feedback.user_agent|default:"Not recorded" }}</p>
            </div>
        </div>
    </div>
</body>
</html>
```

### Step 7: Create Admin Interface
Create `api/feedback/admin.py`:

```python
"""
Admin interface for feedback management.
"""
from django.contrib import admin
from django.utils.html import format_html
from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """Admin interface for feedback submissions."""
    
    list_display = [
        'id', 'category_badge', 'subject', 'name', 'email',
        'status_badge', 'created_at', 'notification_sent'
    ]
    
    list_filter = [
        'category', 'status', 'notification_sent',
        'created_at', 'updated_at'
    ]
    
    search_fields = [
        'name', 'email', 'subject', 'message',
        'user__email', 'user__username'
    ]
    
    readonly_fields = [
        'id', 'user', 'created_at', 'updated_at',
        'ip_address', 'user_agent', 'notification_sent_at'
    ]
    
    fieldsets = (
        ('Feedback Information', {
            'fields': ('id', 'category', 'status', 'subject', 'message')
        }),
        ('Contact Information', {
            'fields': ('user', 'name', 'email')
        }),
        ('Data Request Details', {
            'fields': ('data_source_url', 'data_source_description'),
            'classes': ('collapse',)
        }),
        ('Admin Section', {
            'fields': ('admin_notes',)
        }),
        ('Metadata', {
            'fields': (
                'created_at', 'updated_at', 'ip_address',
                'user_agent', 'notification_sent', 'notification_sent_at'
            ),
            'classes': ('collapse',)
        })
    )
    
    def category_badge(self, obj):
        """Display category as colored badge."""
        colors = {
            'bug': 'red',
            'feature': 'blue',
            'data_request': 'green',
            'improvement': 'orange',
            'other': 'gray'
        }
        color = colors.get(obj.category, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.get_category_display()
        )
    category_badge.short_description = 'Category'
    category_badge.admin_order_field = 'category'
    
    def status_badge(self, obj):
        """Display status as colored badge."""
        colors = {
            'pending': 'orange',
            'acknowledged': 'blue',
            'in_progress': 'purple',
            'resolved': 'green',
            'declined': 'red'
        }
        color = colors.get(obj.status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'
    
    actions = ['mark_acknowledged', 'mark_in_progress', 'mark_resolved', 'mark_declined']
    
    def mark_acknowledged(self, request, queryset):
        """Mark selected feedback as acknowledged."""
        updated = queryset.update(status='acknowledged')
        self.message_user(request, f'{updated} feedback items marked as acknowledged.')
    mark_acknowledged.short_description = 'Mark as Acknowledged'
    
    def mark_in_progress(self, request, queryset):
        """Mark selected feedback as in progress."""
        updated = queryset.update(status='in_progress')
        self.message_user(request, f'{updated} feedback items marked as in progress.')
    mark_in_progress.short_description = 'Mark as In Progress'
    
    def mark_resolved(self, request, queryset):
        """Mark selected feedback as resolved."""
        updated = queryset.update(status='resolved')
        self.message_user(request, f'{updated} feedback items marked as resolved.')
    mark_resolved.short_description = 'Mark as Resolved'
    
    def mark_declined(self, request, queryset):
        """Mark selected feedback as declined."""
        updated = queryset.update(status='declined')
        self.message_user(request, f'{updated} feedback items marked as declined.')
    mark_declined.short_description = 'Mark as Declined'
```

### Step 8: Update Settings
Update `api/gis_project/settings.py`:

```python
# Add to INSTALLED_APPS
INSTALLED_APPS = [
    # ... existing apps ...
    'feedback',  # Add this line
]

# Update Email Configuration (replace console backend)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')  # App password
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='noreply@whats-where.com')
FEEDBACK_EMAIL = env('FEEDBACK_EMAIL', default='admin@whats-where.com')

# Optional: Email timeout
EMAIL_TIMEOUT = 10
```

### Step 9: Update Main URLs
Update `api/gis_project/urls.py`:

```python
urlpatterns = [
    # ... existing patterns ...
    path('api/feedback/', include('feedback.urls')),
]
```

### Step 10: Create and Run Migrations

```bash
# Inside API container
docker exec -it gis_data_platform-api-1 bash
python manage.py makemigrations feedback
python manage.py migrate feedback
```

## Phase 3: Frontend Implementation

### Step 1: Update API Client
Update `frontend/src/services/apiClient.js`:

```javascript
// Add feedback endpoints
export const submitFeedback = async (feedbackData) => {
  const response = await apiClient.post('/api/feedback/submit/', feedbackData);
  return response.data;
};

export const getFeedbackCategories = async () => {
  const response = await apiClient.get('/api/feedback/categories/');
  return response.data;
};
```

### Step 2: Update Feedback Page
Update `frontend/src/pages/FeedbackPage.js`:

```javascript
import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  ArrowLeftIcon, 
  CheckCircleIcon,
  ExclamationCircleIcon 
} from '@heroicons/react/24/outline';
import AnimatedBackground from '../components/AnimatedBackground';
import { submitFeedback, getFeedbackCategories } from '../services/apiClient';

function FeedbackPage() {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    category: 'other',
    subject: '',
    message: '',
    data_source_url: '',
    data_source_description: ''
  });
  const [categories, setCategories] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitStatus, setSubmitStatus] = useState(null);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    // Load categories from API
    loadCategories();
  }, []);

  const loadCategories = async () => {
    try {
      const data = await getFeedbackCategories();
      setCategories(data.categories);
    } catch (error) {
      console.error('Failed to load categories:', error);
      // Fallback categories
      setCategories([
        { value: 'bug', label: 'Bug Report' },
        { value: 'feature', label: 'Feature Request' },
        { value: 'data_request', label: 'Data Source Request' },
        { value: 'improvement', label: 'Improvement Suggestion' },
        { value: 'other', label: 'Other' }
      ]);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    // Clear error for this field
    if (errors[name]) {
      setErrors(prev => ({
        ...prev,
        [name]: null
      }));
    }
  };

  const validateForm = () => {
    const newErrors = {};
    
    if (!formData.name || formData.name.length < 2) {
      newErrors.name = 'Name must be at least 2 characters';
    }
    
    if (!formData.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = 'Please enter a valid email address';
    }
    
    if (!formData.subject || formData.subject.length < 5) {
      newErrors.subject = 'Subject must be at least 5 characters';
    }
    
    if (!formData.message || formData.message.length < 20) {
      newErrors.message = 'Message must be at least 20 characters';
    }
    
    if (formData.category === 'data_request') {
      if (!formData.data_source_url && !formData.data_source_description) {
        newErrors.data_source_url = 'Please provide either a URL or description for the data source';
      }
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!validateForm()) {
      return;
    }
    
    setIsSubmitting(true);
    setSubmitStatus(null);
    
    try {
      const response = await submitFeedback(formData);
      
      setSubmitStatus({
        type: 'success',
        message: response.message || 'Thank you for your feedback! We\'ll review it shortly.'
      });
      
      // Clear form
      setFormData({
        name: '',
        email: '',
        category: 'other',
        subject: '',
        message: '',
        data_source_url: '',
        data_source_description: ''
      });
      
      // Redirect after 3 seconds
      setTimeout(() => {
        navigate('/');
      }, 3000);
      
    } catch (error) {
      console.error('Feedback submission error:', error);
      
      if (error.response?.data?.errors) {
        // Field-specific errors from API
        setErrors(error.response.data.errors);
        setSubmitStatus({
          type: 'error',
          message: 'Please correct the errors below.'
        });
      } else if (error.response?.status === 429) {
        // Rate limiting
        setSubmitStatus({
          type: 'error',
          message: 'Too many submissions. Please try again later.'
        });
      } else {
        // Generic error
        setSubmitStatus({
          type: 'error',
          message: 'Failed to submit feedback. Please try again.'
        });
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--brand-bg-elevated)' }}>
      <AnimatedBackground />
      
      <div className="relative z-10">
        {/* Header */}
        <div className="bg-white/10 backdrop-blur-sm border-b border-white/20">
          <div className="max-w-4xl mx-auto px-6 py-4">
            <button
              onClick={() => navigate(-1)}
              className="flex items-center text-white hover:text-blue-200 transition-colors"
            >
              <ArrowLeftIcon className="h-5 w-5 mr-2" />
              Back
            </button>
          </div>
        </div>

        {/* Main Content */}
        <div className="max-w-4xl mx-auto px-6 py-12">
          <div className="bg-white/10 backdrop-blur-md rounded-lg shadow-xl p-8 border border-white/20">
            <h1 className="text-3xl font-bold text-white mb-2">
              Share Your Feedback
            </h1>
            <p className="text-blue-100 mb-8">
              Help us improve What's Where by sharing your thoughts, reporting issues, or requesting new data sources.
            </p>

            {/* Status Messages */}
            {submitStatus && (
              <div className={`mb-6 p-4 rounded-lg flex items-start ${
                submitStatus.type === 'success' 
                  ? 'bg-green-500/20 border border-green-400/30 text-green-100'
                  : 'bg-red-500/20 border border-red-400/30 text-red-100'
              }`}>
                {submitStatus.type === 'success' ? (
                  <CheckCircleIcon className="h-5 w-5 mr-2 flex-shrink-0 mt-0.5" />
                ) : (
                  <ExclamationCircleIcon className="h-5 w-5 mr-2 flex-shrink-0 mt-0.5" />
                )}
                <span>{submitStatus.message}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-6">
              {/* Name and Email */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label htmlFor="name" className="block text-sm font-medium text-blue-100 mb-2">
                    Your Name *
                  </label>
                  <input
                    type="text"
                    id="name"
                    name="name"
                    value={formData.name}
                    onChange={handleInputChange}
                    className={`w-full px-4 py-2 bg-white/10 border ${
                      errors.name ? 'border-red-400' : 'border-white/30'
                    } rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm`}
                    placeholder="John Doe"
                    required
                  />
                  {errors.name && (
                    <p className="mt-1 text-sm text-red-300">{errors.name}</p>
                  )}
                </div>

                <div>
                  <label htmlFor="email" className="block text-sm font-medium text-blue-100 mb-2">
                    Your Email *
                  </label>
                  <input
                    type="email"
                    id="email"
                    name="email"
                    value={formData.email}
                    onChange={handleInputChange}
                    className={`w-full px-4 py-2 bg-white/10 border ${
                      errors.email ? 'border-red-400' : 'border-white/30'
                    } rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm`}
                    placeholder="john@example.com"
                    required
                  />
                  {errors.email && (
                    <p className="mt-1 text-sm text-red-300">{errors.email}</p>
                  )}
                </div>
              </div>

              {/* Category */}
              <div>
                <label htmlFor="category" className="block text-sm font-medium text-blue-100 mb-2">
                  Feedback Category *
                </label>
                <select
                  id="category"
                  name="category"
                  value={formData.category}
                  onChange={handleInputChange}
                  className="w-full px-4 py-2 bg-white/10 border border-white/30 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm"
                  required
                >
                  {categories.map(cat => (
                    <option key={cat.value} value={cat.value} className="bg-gray-800">
                      {cat.label}
                    </option>
                  ))}
                </select>
              </div>

              {/* Subject */}
              <div>
                <label htmlFor="subject" className="block text-sm font-medium text-blue-100 mb-2">
                  Subject *
                </label>
                <input
                  type="text"
                  id="subject"
                  name="subject"
                  value={formData.subject}
                  onChange={handleInputChange}
                  className={`w-full px-4 py-2 bg-white/10 border ${
                    errors.subject ? 'border-red-400' : 'border-white/30'
                  } rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm`}
                  placeholder="Brief summary of your feedback"
                  required
                />
                {errors.subject && (
                  <p className="mt-1 text-sm text-red-300">{errors.subject}</p>
                )}
              </div>

              {/* Message */}
              <div>
                <label htmlFor="message" className="block text-sm font-medium text-blue-100 mb-2">
                  Your Message *
                </label>
                <textarea
                  id="message"
                  name="message"
                  value={formData.message}
                  onChange={handleInputChange}
                  rows={6}
                  className={`w-full px-4 py-2 bg-white/10 border ${
                    errors.message ? 'border-red-400' : 'border-white/30'
                  } rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm`}
                  placeholder="Please provide detailed feedback..."
                  required
                />
                {errors.message && (
                  <p className="mt-1 text-sm text-red-300">{errors.message}</p>
                )}
              </div>

              {/* Data Source Fields (conditional) */}
              {formData.category === 'data_request' && (
                <>
                  <div>
                    <label htmlFor="data_source_url" className="block text-sm font-medium text-blue-100 mb-2">
                      Data Source URL
                    </label>
                    <input
                      type="url"
                      id="data_source_url"
                      name="data_source_url"
                      value={formData.data_source_url}
                      onChange={handleInputChange}
                      className={`w-full px-4 py-2 bg-white/10 border ${
                        errors.data_source_url ? 'border-red-400' : 'border-white/30'
                      } rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm`}
                      placeholder="https://example.com/data"
                    />
                    {errors.data_source_url && (
                      <p className="mt-1 text-sm text-red-300">{errors.data_source_url}</p>
                    )}
                  </div>

                  <div>
                    <label htmlFor="data_source_description" className="block text-sm font-medium text-blue-100 mb-2">
                      Data Source Description
                    </label>
                    <textarea
                      id="data_source_description"
                      name="data_source_description"
                      value={formData.data_source_description}
                      onChange={handleInputChange}
                      rows={3}
                      className="w-full px-4 py-2 bg-white/10 border border-white/30 rounded-lg text-white placeholder-blue-200/50 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent backdrop-blur-sm"
                      placeholder="Describe the data source and why it would be valuable..."
                    />
                  </div>
                </>
              )}

              {/* Submit Button */}
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className={`px-6 py-3 bg-blue-600 text-white rounded-lg font-medium 
                    ${isSubmitting 
                      ? 'opacity-50 cursor-not-allowed' 
                      : 'hover:bg-blue-700 transform hover:scale-105'
                    } transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-2 focus:ring-offset-transparent`}
                >
                  {isSubmitting ? 'Submitting...' : 'Submit Feedback'}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

export default FeedbackPage;
```

## Phase 4: Docker Configuration

### Step 1: Update .env File
Add to `.env`:

```bash
# Email Configuration
EMAIL_HOST_USER=your-email@yourdomain.com
EMAIL_HOST_PASSWORD=your-16-char-app-password
DEFAULT_FROM_EMAIL=noreply@whats-where.com
FEEDBACK_EMAIL=admin@whats-where.com
```

### Step 2: Update docker-compose.yml
Add environment variables to API service:

```yaml
api:
  environment:
    # ... existing vars ...
    EMAIL_HOST_USER: ${EMAIL_HOST_USER}
    EMAIL_HOST_PASSWORD: ${EMAIL_HOST_PASSWORD}
    DEFAULT_FROM_EMAIL: ${DEFAULT_FROM_EMAIL}
    FEEDBACK_EMAIL: ${FEEDBACK_EMAIL}
```

## Phase 5: Testing

### Step 1: Test Email Configuration

```python
# Test in Django shell
docker exec -it gis_data_platform-api-1 bash
python manage.py shell

from django.core.mail import send_mail
from django.conf import settings

send_mail(
    'Test Email',
    'This is a test email from WhatsWhere.',
    settings.DEFAULT_FROM_EMAIL,
    [settings.FEEDBACK_EMAIL],
    fail_silently=False,
)
```

### Step 2: Test API Endpoint

```bash
# Test feedback submission
curl -X POST http://localhost:8000/api/feedback/submit/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "email": "test@example.com",
    "category": "feature",
    "subject": "Test Feedback",
    "message": "This is a test feedback message to verify the system is working correctly."
  }'
```

### Step 3: Test Frontend Integration
1. Navigate to http://localhost:3000/feedback
2. Fill out the form with test data
3. Submit and verify:
   - Success message appears
   - Email is received
   - Entry appears in database

### Step 4: Verify Database Entry

```sql
-- Check feedback in database
docker exec -it gis_data_platform-db_platform-1 psql -U postgres -d gis_platform

SELECT * FROM feedback ORDER BY created_at DESC LIMIT 5;
```

## Phase 6: Deployment Checklist

### Pre-Deployment
- [ ] Google Workspace 2FA enabled
- [ ] App password generated and stored securely
- [ ] Environment variables configured in production
- [ ] Email templates tested
- [ ] Rate limiting tested
- [ ] Database migrations run

### Security Checklist
- [ ] CSRF protection enabled
- [ ] Rate limiting configured
- [ ] Input validation working
- [ ] XSS prevention in templates
- [ ] SQL injection prevention (using ORM)
- [ ] Email headers sanitised
- [ ] IP logging for spam tracking

### Post-Deployment
- [ ] Send test feedback from production
- [ ] Verify email delivery
- [ ] Check database persistence
- [ ] Monitor error logs
- [ ] Test rate limiting
- [ ] Verify admin panel access

## Troubleshooting

### Common Issues

1. **Email not sending**
   - Verify app password is correct (no spaces)
   - Check 2FA is enabled on Google account
   - Ensure port 587 is not blocked
   - Check Django logs for SMTP errors

2. **Rate limiting too aggressive**
   - Adjust rates in `FeedbackAnonThrottle` and `FeedbackUserThrottle`
   - Clear Redis cache if needed: `docker exec -it gis_data_platform-redis-1 redis-cli FLUSHALL`

3. **CORS errors**
   - Ensure frontend URL is in `CORS_ALLOWED_ORIGINS`
   - Check `CSRF_TRUSTED_ORIGINS` includes frontend URL

4. **Database routing issues**
   - Feedback should automatically go to 'default' database
   - Check `MultiDBRouter` if custom routing needed

5. **Theme not matching**
   - Ensure CSS variables are used: `var(--brand-bg-elevated)`
   - Verify AnimatedBackground component is imported
   - Check theme consistency across components

## Future Enhancements

1. **OAuth2 Implementation** (Required by Jan 2025)
   - Implement Google OAuth2 for email sending
   - Use django-allauth or similar
   - Update email backend configuration

2. **Async Email Sending**
   - Implement Celery task for email sending
   - Add retry logic for failed emails
   - Queue management for high volume

3. **Advanced Spam Prevention**
   - Implement reCAPTCHA
   - Machine learning spam detection
   - IP reputation checking

4. **Feedback Analytics**
   - Dashboard for feedback trends
   - Category-based reporting
   - Response time metrics

5. **User Feedback Portal**
   - Allow users to track their submissions
   - Email updates on status changes
   - Public roadmap integration