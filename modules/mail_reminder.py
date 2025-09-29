"""
Mail Reminder Module
Sends email reminders for file organization tasks and notifications
"""

import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import logging
from pathlib import Path
import json
import schedule
import threading
import time

class MailReminderService:
    """Handles email reminders and notifications for file organization"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.smtp_server = None
        self.email_config = self._load_email_config()
        self._scheduler_running = False
        self._scheduler_thread = None
    
    def _load_email_config(self) -> Dict[str, Any]:
        """Load email configuration from config"""
        return self.config.get('email_config', {
            'enabled': False,
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'email': '',
            'password': '',
            'recipients': []
        })
    
    def configure_email(self, smtp_server: str, smtp_port: int, 
                       email: str, password: str, recipients: List[str]) -> bool:
        """Configure email settings"""
        try:
            # Test connection
            if self._test_connection(smtp_server, smtp_port, email, password):
                self.email_config.update({
                    'enabled': True,
                    'smtp_server': smtp_server,
                    'smtp_port': smtp_port,
                    'email': email,
                    'password': password,
                    'recipients': recipients
                })
                
                # Save to config
                self.config.set('email_config', self.email_config)
                self.logger.info("Email configuration saved successfully")
                return True
            else:
                self.logger.error("Email configuration test failed")
                return False
                
        except Exception as e:
            self.logger.error(f"Error configuring email: {e}")
            return False
    
    def _test_connection(self, smtp_server: str, smtp_port: int, 
                        email: str, password: str) -> bool:
        """Test SMTP connection"""
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls(context=context)
                server.login(email, password)
            return True
        except Exception as e:
            self.logger.error(f"SMTP connection test failed: {e}")
            return False
    
    def send_organization_summary(self, stats: Dict[str, int], 
                                 session_details: Dict[str, Any]) -> bool:
        """Send organization summary email"""
        if not self.email_config.get('enabled', False):
            return False
        
        try:
            subject = f"File Organization Complete - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            
            # Create HTML content
            html_content = self._create_summary_html(stats, session_details)
            
            return self._send_email(subject, html_content, is_html=True)
            
        except Exception as e:
            self.logger.error(f"Error sending organization summary: {e}")
            return False
    
    def send_reminder(self, reminder_type: str, message: str, 
                     attachment_path: Optional[Path] = None) -> bool:
        """Send reminder email"""
        if not self.email_config.get('enabled', False):
            return False
        
        try:
            subject = f"File Organizer Reminder - {reminder_type}"
            
            html_content = f"""
            <html>
                <body>
                    <h2>📁 File Organizer Pro Reminder</h2>
                    <p><strong>Type:</strong> {reminder_type}</p>
                    <p><strong>Message:</strong> {message}</p>
                    <p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    <hr>
                    <p><em>This is an automated reminder from File Organizer Pro</em></p>
                </body>
            </html>
            """
            
            return self._send_email(subject, html_content, is_html=True, 
                                  attachment_path=attachment_path)
            
        except Exception as e:
            self.logger.error(f"Error sending reminder: {e}")
            return False
    
    def send_error_notification(self, error_message: str, 
                               error_details: Dict[str, Any]) -> bool:
        """Send error notification email"""
        if not self.email_config.get('enabled', False):
            return False
        
        try:
            subject = f"File Organizer Error - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            
            html_content = f"""
            <html>
                <body>
                    <h2>⚠️ File Organizer Pro Error</h2>
                    <p><strong>Error:</strong> {error_message}</p>
                    <p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    
                    <h3>Error Details:</h3>
                    <ul>
                        {''.join([f'<li><strong>{k}:</strong> {v}</li>' for k, v in error_details.items()])}
                    </ul>
                    
                    <hr>
                    <p><em>Please check the application logs for more details.</em></p>
                </body>
            </html>
            """
            
            return self._send_email(subject, html_content, is_html=True)
            
        except Exception as e:
            self.logger.error(f"Error sending error notification: {e}")
            return False
    
    def _create_summary_html(self, stats: Dict[str, int], 
                           session_details: Dict[str, Any]) -> str:
        """Create HTML content for organization summary"""
        return f"""
        <html>
            <body>
                <h2>📁 File Organization Summary</h2>
                
                <h3>📊 Statistics</h3>
                <table border="1" style="border-collapse: collapse; width: 100%;">
                    <tr><td><strong>Total Files Processed</strong></td><td>{stats.get('total_files', 0)}</td></tr>
                    <tr><td><strong>Files Organized</strong></td><td>{stats.get('organized_files', 0)}</td></tr>
                    <tr><td><strong>Files Skipped</strong></td><td>{stats.get('skipped_files', 0)}</td></tr>
                    <tr><td><strong>Errors</strong></td><td>{stats.get('errors', 0)}</td></tr>
                    <tr><td><strong>Duplicates Found</strong></td><td>{stats.get('duplicates', 0)}</td></tr>
                </table>
                
                <h3>📋 Session Details</h3>
                <ul>
                    <li><strong>Session ID:</strong> {session_details.get('session_id', 'N/A')}</li>
                    <li><strong>Start Time:</strong> {session_details.get('start_time', 'N/A')}</li>
                    <li><strong>End Time:</strong> {session_details.get('end_time', 'N/A')}</li>
                    <li><strong>Duration:</strong> {session_details.get('duration', 'N/A')}</li>
                </ul>
                
                <h3>📂 Categories Processed</h3>
                <ul>
                    {''.join([f'<li>{category}: {count} files</li>' for category, count in session_details.get('categories', {}).items()])}
                </ul>
                
                <hr>
                <p><em>Generated by File Organizer Pro at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</em></p>
            </body>
        </html>
        """
    
    def _send_email(self, subject: str, content: str, is_html: bool = False,
                   attachment_path: Optional[Path] = None) -> bool:
        """Send email with optional attachment"""
        try:
            msg = MIMEMultipart()
            msg['From'] = self.email_config['email']
            msg['To'] = ', '.join(self.email_config['recipients'])
            msg['Subject'] = subject
            
            # Add body
            if is_html:
                msg.attach(MIMEText(content, 'html'))
            else:
                msg.attach(MIMEText(content, 'plain'))
            
            # Add attachment if provided
            if attachment_path and attachment_path.exists():
                with open(attachment_path, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {attachment_path.name}'
                )
                msg.attach(part)
            
            # Send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.email_config['smtp_server'], 
                            self.email_config['smtp_port']) as server:
                server.starttls(context=context)
                server.login(self.email_config['email'], self.email_config['password'])
                server.sendmail(self.email_config['email'], 
                              self.email_config['recipients'], msg.as_string())
            
            self.logger.info(f"Email sent successfully: {subject}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error sending email: {e}")
            return False
    
    def schedule_daily_reminder(self, time_str: str = "09:00"):
        """Schedule daily organization reminder"""
        try:
            schedule.clear('daily_reminder')
            schedule.every().day.at(time_str).do(
                self._send_daily_reminder
            ).tag('daily_reminder')
            
            if not self._scheduler_running:
                self._start_scheduler()
            
            self.logger.info(f"Daily reminder scheduled for {time_str}")
            
        except Exception as e:
            self.logger.error(f"Error scheduling daily reminder: {e}")
    
    def schedule_weekly_summary(self, day: str = "monday", time_str: str = "10:00"):
        """Schedule weekly organization summary"""
        try:
            schedule.clear('weekly_summary')
            getattr(schedule.every(), day.lower()).at(time_str).do(
                self._send_weekly_summary
            ).tag('weekly_summary')
            
            if not self._scheduler_running:
                self._start_scheduler()
            
            self.logger.info(f"Weekly summary scheduled for {day} at {time_str}")
            
        except Exception as e:
            self.logger.error(f"Error scheduling weekly summary: {e}")
    
    def _send_daily_reminder(self):
        """Send daily organization reminder"""
        message = """
        Don't forget to organize your files today! 
        
        File Organizer Pro is ready to help you:
        • Organize scattered files into categories
        • Find and manage duplicate files
        • Keep your folders clean and structured
        
        Launch the application and start organizing!
        """
        
        self.send_reminder("Daily Organization", message)
    
    def _send_weekly_summary(self):
        """Send weekly organization summary"""
        try:
            # Get statistics from database for the past week
            from core.database import DatabaseManager
            db = DatabaseManager()
            db.initialize()
            
            # This would need to be implemented in the database manager
            # weekly_stats = db.get_weekly_statistics()
            
            message = """
            Here's your weekly file organization summary:
            
            This week you've made great progress keeping your files organized!
            Keep up the good work with File Organizer Pro.
            """
            
            self.send_reminder("Weekly Summary", message)
            
        except Exception as e:
            self.logger.error(f"Error sending weekly summary: {e}")
    
    def _start_scheduler(self):
        """Start the email scheduler"""
        if self._scheduler_running:
            return
        
        self._scheduler_running = True
        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, daemon=True
        )
        self._scheduler_thread.start()
        self.logger.info("Email scheduler started")
    
    def _scheduler_loop(self):
        """Email scheduler main loop"""
        while self._scheduler_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
            except Exception as e:
                self.logger.error(f"Email scheduler error: {e}")
                time.sleep(60)
    
    def stop_scheduler(self):
        """Stop the email scheduler"""
        self._scheduler_running = False
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=5.0)
        schedule.clear()
        self.logger.info("Email scheduler stopped")
    
    def get_email_status(self) -> Dict[str, Any]:
        """Get current email service status"""
        return {
            'enabled': self.email_config.get('enabled', False),
            'configured': bool(self.email_config.get('email')),
            'recipients_count': len(self.email_config.get('recipients', [])),
            'scheduler_running': self._scheduler_running,
            'scheduled_jobs': len(schedule.jobs)
        }