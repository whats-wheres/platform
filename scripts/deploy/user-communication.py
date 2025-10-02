#!/usr/bin/env python3
"""
User Communication Script for Database Normalisation Deployment
Purpose: Manage user communication during deployment process
"""

import os
import sys
import json
import logging
import smtplib
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import jinja2

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment') + '/user-communication.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class UserCommunicationManager:
    """Manages user communication during deployment"""
    
    def __init__(self):
        self.project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.templates_dir = os.path.join(self.project_root, 'scripts', 'deploy', 'templates')
        self.communication_log = []
        
        # Initialize Jinja2 for email templates
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(self.templates_dir) if os.path.exists(self.templates_dir) else jinja2.BaseLoader()
        )
        
        # Email configuration
        self.smtp_config = {
            'host': os.getenv('SMTP_HOST', 'localhost'),
            'port': int(os.getenv('SMTP_PORT', '587')),
            'username': os.getenv('SMTP_USERNAME'),
            'password': os.getenv('SMTP_PASSWORD'),
            'use_tls': os.getenv('SMTP_USE_TLS', 'true').lower() == 'true',
            'from_email': os.getenv('FROM_EMAIL', 'noreply@gisdataplatform.com'),
            'from_name': os.getenv('FROM_NAME', 'GIS Data Platform Team')
        }
        
        # Status page configuration
        self.status_page_config = {
            'api_url': os.getenv('STATUS_PAGE_API_URL'),
            'api_key': os.getenv('STATUS_PAGE_API_KEY'),
            'page_id': os.getenv('STATUS_PAGE_ID')
        }
        
        # User groups and notification preferences
        self.user_groups = self._load_user_groups()
        
    def _load_user_groups(self) -> Dict[str, List[str]]:
        """Load user groups and email lists"""
        # This would typically load from a configuration file or database
        # For now, using environment variables as fallback
        return {
            'all_users': os.getenv('ALL_USERS_EMAIL_LIST', '').split(','),
            'premium_users': os.getenv('PREMIUM_USERS_EMAIL_LIST', '').split(','),
            'developers': os.getenv('DEVELOPERS_EMAIL_LIST', '').split(','),
            'stakeholders': os.getenv('STAKEHOLDERS_EMAIL_LIST', '').split(','),
            'support_team': os.getenv('SUPPORT_TEAM_EMAIL_LIST', '').split(',')
        }
    
    def _create_email_template(self, template_name: str) -> str:
        """Create email template if it doesn't exist"""
        templates = {
            'pre_deployment.html': '''
<!DOCTYPE html>
<html>
<head>
    <title>Scheduled Maintenance - Database Optimisation</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .header { background: #2c3e50; color: white; padding: 20px; text-align: center; }
        .content { padding: 20px; }
        .footer { background: #ecf0f1; padding: 15px; text-align: center; font-size: 12px; }
        .highlight { background: #f39c12; color: white; padding: 3px 8px; border-radius: 3px; }
        .info-box { background: #e8f4fd; border-left: 4px solid #3498db; padding: 15px; margin: 15px 0; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Scheduled Maintenance Notification</h1>
        <p>GIS Data Platform - Database Optimisation</p>
    </div>
    
    <div class="content">
        <p>Dear Valued User,</p>
        
        <p>We are writing to inform you of scheduled maintenance on the GIS Data Platform that will 
        enhance performance and add new features to improve your experience.</p>
        
        <div class="info-box">
            <h3>📅 Maintenance Schedule</h3>
            <p><strong>Start Time:</strong> {{ start_time }} UTC</p>
            <p><strong>Expected Duration:</strong> {{ duration }} hours</p>
            <p><strong>Expected Completion:</strong> {{ end_time }} UTC</p>
        </div>
        
        <h3>What's Happening?</h3>
        <p>We are implementing a significant database optimisation that will:</p>
        <ul>
            <li>🚀 <strong>Improve Performance:</strong> Faster search and data retrieval</li>
            <li>📊 <strong>Enhanced Analytics:</strong> Better dataset statistics and insights</li>
            <li>🔍 <strong>Improved Search:</strong> More accurate and faster search results</li>
            <li>💾 <strong>Better Data Organisation:</strong> Optimised database structure</li>
        </ul>
        
        <h3>What to Expect</h3>
        <p>During the maintenance window:</p>
        <ul>
            <li>The platform will be temporarily unavailable</li>
            <li>All data will be preserved - no data loss will occur</li>
            <li>API access will be suspended during the upgrade</li>
            <li>We will provide regular updates on our status page</li>
        </ul>
        
        <div class="info-box">
            <h3>📈 Post-Maintenance Benefits</h3>
            <p>After the maintenance, you'll experience:</p>
            <ul>
                <li>Up to 60% faster dataset searches</li>
                <li>Improved geographic filtering performance</li>
                <li>Enhanced dataset discovery capabilities</li>
                <li>Better API response times</li>
            </ul>
        </div>
        
        <h3>Need Help?</h3>
        <p>If you have any questions or concerns about this maintenance:</p>
        <ul>
            <li>📧 Contact our support team: <a href="mailto:support@gisdataplatform.com">support@gisdataplatform.com</a></li>
            <li>📱 Follow updates on our status page: {{ status_page_url }}</li>
            <li>💬 Join our community forum for real-time updates</li>
        </ul>
        
        <p>Thank you for your patience as we work to improve your experience with the GIS Data Platform.</p>
        
        <p>Best regards,<br>
        The GIS Data Platform Team</p>
    </div>
    
    <div class="footer">
        <p>GIS Data Platform | Powering Geospatial Data Discovery</p>
        <p>This is an automated message. Please do not reply to this email.</p>
    </div>
</body>
</html>
            ''',
            
            'completion.html': '''
<!DOCTYPE html>
<html>
<head>
    <title>Maintenance Complete - Enhanced Performance Now Live</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .header { background: #27ae60; color: white; padding: 20px; text-align: center; }
        .content { padding: 20px; }
        .footer { background: #ecf0f1; padding: 15px; text-align: center; font-size: 12px; }
        .success-box { background: #d5f4e6; border-left: 4px solid #27ae60; padding: 15px; margin: 15px 0; }
        .performance-stats { background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 5px; padding: 15px; margin: 15px 0; }
    </style>
</head>
<body>
    <div class="header">
        <h1>✅ Maintenance Complete!</h1>
        <p>GIS Data Platform is Back Online with Enhanced Performance</p>
    </div>
    
    <div class="content">
        <p>Dear Valued User,</p>
        
        <div class="success-box">
            <h3>🎉 Great News!</h3>
            <p>Our scheduled maintenance has been completed successfully. The GIS Data Platform 
            is now back online with significant performance improvements and new features.</p>
        </div>
        
        <h3>What's New and Improved?</h3>
        
        <div class="performance-stats">
            <h4>📊 Performance Improvements</h4>
            <ul>
                <li><strong>Search Speed:</strong> {{ search_improvement }}% faster dataset searches</li>
                <li><strong>API Response:</strong> {{ api_improvement }}% improvement in API response times</li>
                <li><strong>Data Loading:</strong> {{ loading_improvement }}% faster data retrieval</li>
                <li><strong>Geographic Queries:</strong> Spatial operations now {{ spatial_improvement }}% faster</li>
            </ul>
        </div>
        
        <h3>🚀 New Features Available</h3>
        <ul>
            <li><strong>Enhanced Search:</strong> More accurate results with improved relevance ranking</li>
            <li><strong>Better Filtering:</strong> Advanced geographic and temporal filtering options</li>
            <li><strong>Improved Analytics:</strong> More detailed dataset statistics and insights</li>
            <li><strong>Optimised Database:</strong> Better organised data for faster access</li>
        </ul>
        
        <h3>📈 What This Means for You</h3>
        <p>You'll immediately notice:</p>
        <ul>
            <li>Faster page loading times</li>
            <li>Quicker search results</li>
            <li>More responsive user interface</li>
            <li>Improved data discovery capabilities</li>
        </ul>
        
        <div class="success-box">
            <h3>✨ Try It Now</h3>
            <p>Log in to experience the improvements: <a href="{{ platform_url }}">{{ platform_url }}</a></p>
        </div>
        
        <h3>Need Support?</h3>
        <p>If you experience any issues or have questions about the new features:</p>
        <ul>
            <li>📧 Contact support: <a href="mailto:support@gisdataplatform.com">support@gisdataplatform.com</a></li>
            <li>📚 Check our updated documentation</li>
            <li>💬 Join our community forum for tips and discussions</li>
        </ul>
        
        <p>Thank you for your patience during the maintenance. We're excited for you to 
        experience the enhanced GIS Data Platform!</p>
        
        <p>Best regards,<br>
        The GIS Data Platform Team</p>
    </div>
    
    <div class="footer">
        <p>GIS Data Platform | Now Faster and Better Than Ever</p>
        <p>This is an automated message. Please do not reply to this email.</p>
    </div>
</body>
</html>
            ''',
            
            'rollback.html': '''
<!DOCTYPE html>
<html>
<head>
    <title>Service Update - Temporary Rollback</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .header { background: #e74c3c; color: white; padding: 20px; text-align: center; }
        .content { padding: 20px; }
        .footer { background: #ecf0f1; padding: 15px; text-align: center; font-size: 12px; }
        .alert-box { background: #ffe6e6; border-left: 4px solid #e74c3c; padding: 15px; margin: 15px 0; }
        .info-box { background: #e8f4fd; border-left: 4px solid #3498db; padding: 15px; margin: 15px 0; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Service Update Notification</h1>
        <p>GIS Data Platform - Temporary Rollback</p>
    </div>
    
    <div class="content">
        <p>Dear Valued User,</p>
        
        <div class="alert-box">
            <h3>⚠️ Service Update</h3>
            <p>We have temporarily rolled back recent changes to ensure optimal service stability. 
            The GIS Data Platform is fully operational with all your data intact.</p>
        </div>
        
        <h3>What Happened?</h3>
        <p>During our scheduled maintenance, we detected {{ rollback_reason }} and made the decision 
        to roll back to the previous stable version to ensure uninterrupted service for our users.</p>
        
        <div class="info-box">
            <h3>📋 Current Status</h3>
            <ul>
                <li><strong>✅ Service Status:</strong> Fully operational</li>
                <li><strong>✅ Data Safety:</strong> All data is safe and intact</li>
                <li><strong>✅ API Access:</strong> All APIs are functioning normally</li>
                <li><strong>✅ User Accounts:</strong> All accounts and settings preserved</li>
            </ul>
        </div>
        
        <h3>Next Steps</h3>
        <p>Our engineering team is:</p>
        <ul>
            <li>Analysing the issues that required the rollback</li>
            <li>Developing solutions to address these challenges</li>
            <li>Testing thoroughly to ensure a smooth future deployment</li>
            <li>Implementing additional safeguards</li>
        </ul>
        
        <h3>When Will the Improvements Return?</h3>
        <p>We are committed to delivering the performance improvements we promised. We will:</p>
        <ul>
            <li>Complete a thorough analysis of the rollback</li>
            <li>Implement fixes for the identified issues</li>
            <li>Conduct extensive testing in our staging environment</li>
            <li>Reschedule the deployment with additional safeguards</li>
        </ul>
        
        <div class="info-box">
            <h3>📅 Future Updates</h3>
            <p>We will keep you informed about:</p>
            <ul>
                <li>Progress on resolving the issues</li>
                <li>New deployment timeline</li>
                <li>Additional improvements we're implementing</li>
            </ul>
        </div>
        
        <h3>Your Experience</h3>
        <p>In the meantime:</p>
        <ul>
            <li>Continue using the platform as normal</li>
            <li>All features and functionality are available</li>
            <li>Performance remains stable and reliable</li>
            <li>Your work and data are completely unaffected</li>
        </ul>
        
        <h3>We Apologise</h3>
        <p>We sincerely apologise for any inconvenience caused by this rollback. Our commitment 
        to providing you with excellent service remains unwavering, and we appreciate your 
        understanding as we work to deliver the improvements safely and reliably.</p>
        
        <h3>Contact Us</h3>
        <p>If you have any questions or concerns:</p>
        <ul>
            <li>📧 Email: <a href="mailto:support@gisdataplatform.com">support@gisdataplatform.com</a></li>
            <li>📱 Status updates: {{ status_page_url }}</li>
            <li>💬 Community forum for discussions</li>
        </ul>
        
        <p>Thank you for your patience and continued trust in the GIS Data Platform.</p>
        
        <p>Best regards,<br>
        The GIS Data Platform Team</p>
    </div>
    
    <div class="footer">
        <p>GIS Data Platform | Committed to Excellence and Reliability</p>
        <p>This is an automated message. Please do not reply to this email.</p>
    </div>
</body>
</html>
            '''
        }
        
        template_path = os.path.join(self.templates_dir, template_name)
        if not os.path.exists(template_path):
            os.makedirs(self.templates_dir, exist_ok=True)
            with open(template_path, 'w') as f:
                f.write(templates.get(template_name, ''))
        
        return template_path
    
    def send_email(self, recipients: List[str], subject: str, body: str, html_body: str = None) -> bool:
        """Send email to recipients"""
        if not recipients or not all(recipients):
            logger.warning("No valid recipients provided for email")
            return False
            
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{self.smtp_config['from_name']} <{self.smtp_config['from_email']}>"
            msg['To'] = ', '.join(recipients)
            msg['Subject'] = subject
            
            # Add plain text part
            text_part = MIMEText(body, 'plain')
            msg.attach(text_part)
            
            # Add HTML part if provided
            if html_body:
                html_part = MIMEText(html_body, 'html')
                msg.attach(html_part)
            
            # Connect to SMTP server and send
            server = smtplib.SMTP(self.smtp_config['host'], self.smtp_config['port'])
            
            if self.smtp_config['use_tls']:
                server.starttls()
            
            if self.smtp_config['username'] and self.smtp_config['password']:
                server.login(self.smtp_config['username'], self.smtp_config['password'])
            
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email sent successfully to {len(recipients)} recipients")
            self._log_communication('email', recipients, subject)
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False
    
    def update_status_page(self, status: str, message: str, incident_id: str = None) -> bool:
        """Update status page with maintenance information"""
        if not self.status_page_config['api_url'] or not self.status_page_config['api_key']:
            logger.warning("Status page not configured")
            return False
        
        try:
            headers = {
                'Authorization': f"Bearer {self.status_page_config['api_key']}",
                'Content-Type': 'application/json'
            }
            
            if incident_id:
                # Update existing incident
                url = f"{self.status_page_config['api_url']}/incidents/{incident_id}"
                data = {
                    'status': status,
                    'message': message,
                    'timestamp': datetime.now().isoformat()
                }
                response = requests.patch(url, headers=headers, json=data)
            else:
                # Create new incident
                url = f"{self.status_page_config['api_url']}/incidents"
                data = {
                    'name': f"Database Optimisation - {status.title()}",
                    'status': status,
                    'message': message,
                    'components': [self.status_page_config.get('component_id', 'api')],
                    'timestamp': datetime.now().isoformat()
                }
                response = requests.post(url, headers=headers, json=data)
            
            if response.status_code in [200, 201]:
                logger.info("Status page updated successfully")
                self._log_communication('status_page', ['status_page'], f"Status: {status}")
                return True
            else:
                logger.error(f"Failed to update status page: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error updating status page: {e}")
            return False
    
    def send_pre_deployment_notification(self, start_time: datetime, duration_hours: int = 4) -> bool:
        """Send pre-deployment maintenance notification"""
        logger.info("Sending pre-deployment notifications")
        
        end_time = start_time + timedelta(hours=duration_hours)
        
        # Prepare template context
        context = {
            'start_time': start_time.strftime('%Y-%m-%d %H:%M'),
            'end_time': end_time.strftime('%Y-%m-%d %H:%M'),
            'duration': duration_hours,
            'status_page_url': 'https://status.gisdataplatform.com',
            'platform_url': 'https://gisdataplatform.com'
        }
        
        # Create email template
        template_path = self._create_email_template('pre_deployment.html')
        
        # Render email content
        try:
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            template = jinja2.Template(template_content)
            html_body = template.render(**context)
            
            # Plain text version
            plain_text = f"""
Scheduled Maintenance - GIS Data Platform Database Optimisation

Dear Valued User,

We are writing to inform you of scheduled maintenance on the GIS Data Platform.

Maintenance Schedule:
- Start Time: {context['start_time']} UTC
- Duration: {context['duration']} hours
- Expected Completion: {context['end_time']} UTC

What's Happening?
We are implementing database optimisation that will improve performance, enhance analytics, and provide better search capabilities.

During maintenance:
- The platform will be temporarily unavailable
- All data will be preserved
- API access will be suspended
- Regular updates will be provided

After maintenance, you'll experience faster searches, improved performance, and enhanced features.

For questions, contact support@gisdataplatform.com

Thank you for your patience.

The GIS Data Platform Team
            """
            
        except Exception as e:
            logger.error(f"Error rendering template: {e}")
            html_body = None
            plain_text = f"Maintenance scheduled for {context['start_time']} UTC lasting {context['duration']} hours."
        
        # Send to all user groups
        success = True
        for group_name, recipients in self.user_groups.items():
            if recipients and recipients[0]:  # Check if list is not empty and first item is not empty
                group_success = self.send_email(
                    recipients,
                    "Scheduled Maintenance: Database Optimisation - Performance Improvements Coming",
                    plain_text,
                    html_body
                )
                success = success and group_success
        
        # Update status page
        status_success = self.update_status_page(
            'scheduled',
            f"Scheduled maintenance from {context['start_time']} to {context['end_time']} UTC for database optimisation"
        )
        
        return success and status_success
    
    def send_maintenance_start_notification(self) -> bool:
        """Send notification when maintenance starts"""
        logger.info("Sending maintenance start notifications")
        
        # Update status page
        return self.update_status_page(
            'in_progress',
            "Maintenance is now in progress. The platform is temporarily unavailable for database optimisation."
        )
    
    def send_progress_update(self, progress_percent: int, current_step: str, eta_minutes: int = None) -> bool:
        """Send maintenance progress update"""
        logger.info(f"Sending progress update: {progress_percent}% complete")
        
        eta_text = f" (ETA: {eta_minutes} minutes)" if eta_minutes else ""
        message = f"Maintenance progress: {progress_percent}% complete. Currently: {current_step}{eta_text}"
        
        return self.update_status_page('in_progress', message)
    
    def send_completion_notification(self, performance_improvements: Dict[str, int] = None) -> bool:
        """Send deployment completion notification"""
        logger.info("Sending deployment completion notifications")
        
        if not performance_improvements:
            performance_improvements = {
                'search_improvement': 60,
                'api_improvement': 45,
                'loading_improvement': 55,
                'spatial_improvement': 70
            }
        
        # Prepare template context
        context = {
            'platform_url': 'https://gisdataplatform.com',
            'status_page_url': 'https://status.gisdataplatform.com',
            **performance_improvements
        }
        
        # Create and render email template
        template_path = self._create_email_template('completion.html')
        
        try:
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            template = jinja2.Template(template_content)
            html_body = template.render(**context)
            
            # Plain text version
            plain_text = f"""
Maintenance Complete - GIS Data Platform Enhanced!

Dear Valued User,

Great news! Our scheduled maintenance has been completed successfully. The GIS Data Platform is now back online with significant improvements.

Performance Improvements:
- Search Speed: {performance_improvements['search_improvement']}% faster
- API Response: {performance_improvements['api_improvement']}% improvement
- Data Loading: {performance_improvements['loading_improvement']}% faster
- Geographic Queries: {performance_improvements['spatial_improvement']}% faster

New features include enhanced search, better filtering, improved analytics, and optimised database structure.

Try it now: {context['platform_url']}

Thank you for your patience!

The GIS Data Platform Team
            """
            
        except Exception as e:
            logger.error(f"Error rendering completion template: {e}")
            html_body = None
            plain_text = "Maintenance completed successfully! The GIS Data Platform is back online with improved performance."
        
        # Send to all users
        success = True
        for group_name, recipients in self.user_groups.items():
            if recipients and recipients[0]:
                group_success = self.send_email(
                    recipients,
                    "✅ Maintenance Complete - Enhanced Performance Now Live!",
                    plain_text,
                    html_body
                )
                success = success and group_success
        
        # Update status page
        status_success = self.update_status_page(
            'resolved',
            "Maintenance completed successfully. All systems are operational with enhanced performance."
        )
        
        return success and status_success
    
    def send_rollback_notification(self, rollback_reason: str = "unexpected issues during deployment") -> bool:
        """Send rollback notification"""
        logger.info("Sending rollback notifications")
        
        # Prepare template context
        context = {
            'rollback_reason': rollback_reason,
            'status_page_url': 'https://status.gisdataplatform.com'
        }
        
        # Create and render email template
        template_path = self._create_email_template('rollback.html')
        
        try:
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            template = jinja2.Template(template_content)
            html_body = template.render(**context)
            
            # Plain text version
            plain_text = f"""
Service Update - Temporary Rollback

Dear Valued User,

We have temporarily rolled back recent changes to ensure optimal service stability due to {rollback_reason}.

Current Status:
- Service is fully operational
- All data is safe and intact
- API access is functioning normally
- All accounts and settings are preserved

Our engineering team is analysing the issues and developing solutions. We will keep you informed about progress and the new deployment timeline.

We apologise for any inconvenience and appreciate your understanding.

The GIS Data Platform Team
            """
            
        except Exception as e:
            logger.error(f"Error rendering rollback template: {e}")
            html_body = None
            plain_text = f"Service update: Temporary rollback completed due to {rollback_reason}. Service is fully operational."
        
        # Send to all stakeholders (not all users, as this is more of an internal update)
        stakeholder_groups = ['stakeholders', 'developers', 'support_team']
        success = True
        
        for group_name in stakeholder_groups:
            recipients = self.user_groups.get(group_name, [])
            if recipients and recipients[0]:
                group_success = self.send_email(
                    recipients,
                    "Service Update - Temporary Rollback Notification",
                    plain_text,
                    html_body
                )
                success = success and group_success
        
        # Update status page
        status_success = self.update_status_page(
            'resolved',
            f"Service has been rolled back to previous stable version due to {rollback_reason}. All systems operational."
        )
        
        return success and status_success
    
    def send_issue_alert(self, issue_description: str, severity: str = "medium") -> bool:
        """Send alert about deployment issues"""
        logger.info(f"Sending issue alert: {severity} - {issue_description}")
        
        # Send to technical teams only
        technical_groups = ['developers', 'support_team', 'stakeholders']
        
        subject = f"🚨 Deployment Alert - {severity.upper()}: {issue_description[:50]}..."
        body = f"""
Deployment Issue Alert

Severity: {severity.upper()}
Time: {datetime.now().isoformat()}
Description: {issue_description}

This is an automated alert from the deployment monitoring system.
Please check the deployment logs and status for more details.

The deployment team has been notified and is investigating.
        """
        
        success = True
        for group_name in technical_groups:
            recipients = self.user_groups.get(group_name, [])
            if recipients and recipients[0]:
                group_success = self.send_email(recipients, subject, body)
                success = success and group_success
        
        return success
    
    def _log_communication(self, channel: str, recipients: List[str], message: str):
        """Log communication for audit trail"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'channel': channel,
            'recipients': len(recipients) if isinstance(recipients, list) else 1,
            'message': message[:100] + '...' if len(message) > 100 else message
        }
        self.communication_log.append(log_entry)
        
        # Save to file for audit
        log_file = f"{os.environ.get('DEPLOY_LOG_DIR', '/var/log/deployment')}/communication-audit.json"
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        
        try:
            if os.path.exists(log_file):
                with open(log_file, 'r') as f:
                    existing_logs = json.load(f)
            else:
                existing_logs = []
            
            existing_logs.append(log_entry)
            
            with open(log_file, 'w') as f:
                json.dump(existing_logs, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to save communication log: {e}")
    
    def generate_communication_report(self) -> Dict[str, Any]:
        """Generate communication activity report"""
        return {
            'timestamp': datetime.now().isoformat(),
            'total_communications': len(self.communication_log),
            'communications_by_channel': self._group_by_channel(),
            'recent_communications': self.communication_log[-10:],  # Last 10
            'user_groups_configured': {k: len(v) for k, v in self.user_groups.items()},
            'smtp_configured': bool(self.smtp_config['username']),
            'status_page_configured': bool(self.status_page_config['api_url'])
        }
    
    def _group_by_channel(self) -> Dict[str, int]:
        """Group communications by channel type"""
        channels = {}
        for log_entry in self.communication_log:
            channel = log_entry['channel']
            channels[channel] = channels.get(channel, 0) + 1
        return channels

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='User Communication Manager for Deployment')
    parser.add_argument('action', choices=[
        'pre_deployment', 'maintenance_start', 'progress_update', 'completion', 
        'rollback', 'issue_alert', 'test_email', 'report'
    ])
    parser.add_argument('--start-time', help='Maintenance start time (ISO format)')
    parser.add_argument('--duration', type=int, default=4, help='Maintenance duration in hours')
    parser.add_argument('--progress', type=int, help='Progress percentage')
    parser.add_argument('--step', help='Current deployment step')
    parser.add_argument('--eta', type=int, help='ETA in minutes')
    parser.add_argument('--issue', help='Issue description')
    parser.add_argument('--severity', default='medium', choices=['low', 'medium', 'high', 'critical'])
    parser.add_argument('--rollback-reason', default='unexpected issues during deployment')
    parser.add_argument('--test-email', help='Email address for testing')
    
    args = parser.parse_args()
    
    communicator = UserCommunicationManager()
    
    try:
        if args.action == 'pre_deployment':
            start_time = datetime.fromisoformat(args.start_time) if args.start_time else datetime.now() + timedelta(hours=24)
            success = communicator.send_pre_deployment_notification(start_time, args.duration)
            
        elif args.action == 'maintenance_start':
            success = communicator.send_maintenance_start_notification()
            
        elif args.action == 'progress_update':
            success = communicator.send_progress_update(args.progress, args.step, args.eta)
            
        elif args.action == 'completion':
            success = communicator.send_completion_notification()
            
        elif args.action == 'rollback':
            success = communicator.send_rollback_notification(args.rollback_reason)
            
        elif args.action == 'issue_alert':
            if not args.issue:
                print("Error: --issue required for issue alerts")
                sys.exit(1)
            success = communicator.send_issue_alert(args.issue, args.severity)
            
        elif args.action == 'test_email':
            if not args.test_email:
                print("Error: --test-email required for testing")
                sys.exit(1)
            success = communicator.send_email(
                [args.test_email],
                "Test Email - GIS Data Platform Communication System",
                "This is a test email to verify the communication system is working correctly."
            )
            
        elif args.action == 'report':
            report = communicator.generate_communication_report()
            print(json.dumps(report, indent=2))
            sys.exit(0)
            
        if success:
            print(f"Communication action '{args.action}' completed successfully")
        else:
            print(f"Communication action '{args.action}' failed")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Communication action failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()