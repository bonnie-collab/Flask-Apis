"""
Flask Forgot Password API with OTP-based Reset
Author: Bonnie Collab
Date: 2026-03-08
"""

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash
import os
from dotenv import load_dotenv
import logging
from datetime import datetime, timedelta
import secrets
import hashlib
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JSON_SORT_KEYS'] = False

# Initialize extensions
db = SQLAlchemy(app)
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# CONSTANTS
# ============================================================================

OTP_LENGTH = 6
OTP_VALIDITY_MINUTES = 15
MAX_OTP_ATTEMPTS = 5
OTP_RETRY_LOCK_MINUTES = 30
MIN_PASSWORD_LENGTH = 8

# ============================================================================
# DATABASE MODELS
# ============================================================================

class User(db.Model):
    """User model"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password = db.Column(db.String(255), nullable=False)
    username = db.Column(db.String(255), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    otp_records = db.relationship('OTPRecord', back_populates='user', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'username': self.username,
            'created_at': self.created_at.isoformat(),
        }


class OTPRecord(db.Model):
    """OTP Record model for password reset"""
    __tablename__ = 'otp_records'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), db.ForeignKey('users.email'), nullable=False, index=True)
    otp_hash = db.Column(db.String(255), nullable=False)  # SHA-256 hash
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    attempts = db.Column(db.Integer, default=0)
    is_used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', back_populates='otp_records')
    
    def is_expired(self):
        """Check if OTP is expired"""
        return datetime.utcnow() > self.expires_at
    
    def is_locked_out(self):
        """Check if OTP is locked due to too many attempts"""
        if self.attempts >= MAX_OTP_ATTEMPTS:
            lockout_time = self.created_at + timedelta(minutes=OTP_RETRY_LOCK_MINUTES)
            return datetime.utcnow() < lockout_time
        return False


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def generate_otp(length=OTP_LENGTH):
    """Generate a cryptographically secure OTP"""
    return f"{secrets.randbelow(10**length):0{length}d}"


def hash_otp(otp):
    """Hash OTP using SHA-256"""
    return hashlib.sha256(otp.encode()).hexdigest()


def verify_otp_hash(otp, otp_hash):
    """Verify OTP against hash"""
    return hash_otp(otp) == otp_hash


def send_otp_email(email, otp, username):
    """Send OTP via email"""
    try:
        sender_email = os.getenv('EMAIL_USER')
        sender_password = os.getenv('EMAIL_PASSWORD')
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        
        # Create email message
        message = MIMEMultipart('alternative')
        message['Subject'] = 'Password Reset OTP'
        message['From'] = sender_email
        message['To'] = email
        
        # Plain text version
        text = f"""
Hello {username},

You requested a password reset. Use the OTP below to reset your password:

{otp}

This OTP is valid for {OTP_VALIDITY_MINUTES} minutes.

If you didn't request this, please ignore this email.

Best regards,
Your Application Team
        """
        
        # HTML version
        html = f"""
<html>
  <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
      <h2 style="color: #007bff;">Password Reset Request</h2>
      <p>Hello <strong>{username}</strong>,</p>
      <p>You requested a password reset. Use the OTP below to reset your password:</p>
      <div style="background-color: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
        <h3 style="color: #007bff; font-size: 24px; letter-spacing: 2px; text-align: center; margin: 0;">
          {otp}
        </h3>
      </div>
      <p style="color: #666;">This OTP is valid for <strong>{OTP_VALIDITY_MINUTES} minutes</strong>.</p>
      <p style="color: #999; font-size: 12px;">
        If you didn't request this, please ignore this email. Do not share this OTP with anyone.
      </p>
      <hr style="border: none; border-top: 1px solid #ddd;">
      <p style="color: #999; font-size: 12px;">Best regards,<br>Your Application Team</p>
    </div>
  </body>
</html>
        """
        
        part1 = MIMEText(text, 'plain')
        part2 = MIMEText(html, 'html')
        message.attach(part1)
        message.attach(part2)
        
        # Send email
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            server.send_message(message)
        
        logger.info(f"OTP email sent successfully to {email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send OTP email to {email}: {str(e)}")
        return False


def get_valid_otp_record(email):
    """Get the latest valid (non-expired, non-used) OTP record for an email"""
    return OTPRecord.query.filter_by(
        email=email,
        is_used=False
    ).filter(
        OTPRecord.expires_at > datetime.utcnow()
    ).order_by(OTPRecord.created_at.desc()).first()


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'timestamp': datetime.utcnow().isoformat()}), 200


@app.route('/api/forgot-password', methods=['POST'])
@limiter.limit("3 per minute")  # Rate limit: 3 requests per minute
def forgot_password():
    """
    Request a password reset OTP
    POST /api/forgot-password
    
    Request JSON:
    {
        "email": "user@example.com"
    }
    """
    try:
        data = request.get_json()
        
        # Validate input
        if not data or 'email' not in data:
            return jsonify({'error': 'Email is required'}), 400
        
        email = data.get('email', '').strip().lower()
        
        # Basic email validation
        if not email or '@' not in email or '.' not in email:
            return jsonify({
                'message': 'If an account exists, an OTP has been sent to your email'
            }), 200
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        if not user:
            # Don't reveal if email exists (security best practice)
            logger.warning(f"Password reset requested for non-existent email: {email}")
            return jsonify({
                'message': 'If an account exists, an OTP has been sent to your email'
            }), 200
        
        # Check for recent OTP requests (rate limiting - 2 minutes)
        recent_otp = OTPRecord.query.filter_by(email=email).filter(
            OTPRecord.created_at > datetime.utcnow() - timedelta(minutes=2)
        ).first()
        
        if recent_otp:
            return jsonify({
                'error': 'Please wait 2 minutes before requesting another OTP',
                'retry_after': 120
            }), 429
        
        # Generate OTP
        otp = generate_otp()
        otp_hash = hash_otp(otp)
        expires_at = datetime.utcnow() + timedelta(minutes=OTP_VALIDITY_MINUTES)
        
        # Create OTP record
        otp_record = OTPRecord(
            email=email,
            otp_hash=otp_hash,
            expires_at=expires_at,
            attempts=0,
            is_used=False
        )
        db.session.add(otp_record)
        db.session.commit()
        
        # Send OTP via email
        email_sent = send_otp_email(email, otp, user.username)
        
        if not email_sent:
            db.session.delete(otp_record)
            db.session.commit()
            return jsonify({
                'error': 'Failed to send OTP email. Please try again later.'
            }), 500
        
        logger.info(f"OTP generated and sent for user: {email}")
        
        return jsonify({
            'message': 'OTP sent to your email',
            'expires_in': f'{OTP_VALIDITY_MINUTES} minutes'
        }), 200
    
    except Exception as e:
        logger.error(f"Error in forgot_password: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/verify-otp', methods=['POST'])
@limiter.limit("10 per minute")
def verify_otp():
    """
    Verify the OTP
    POST /api/verify-otp
    
    Request JSON:
    {
        "email": "user@example.com",
        "otp": "123456"
    }
    """
    try:
        data = request.get_json()
        
        # Validate input
        if not data or 'email' not in data or 'otp' not in data:
            return jsonify({'error': 'Email and OTP are required'}), 400
        
        email = data.get('email', '').strip().lower()
        otp = data.get('otp', '').strip()
        
        # Validate email
        if not email or '@' not in email:
            return jsonify({'error': 'Valid email is required'}), 400
        
        # Validate OTP format
        if not otp or len(otp) != OTP_LENGTH or not otp.isdigit():
            return jsonify({'error': f'OTP must be {OTP_LENGTH} digits'}), 400
        
        # Get valid OTP record
        otp_record = get_valid_otp_record(email)
        
        if not otp_record:
            return jsonify({
                'error': 'No valid OTP found. Request a new one.'
            }), 400
        
        # Check if locked out
        if otp_record.is_locked_out():
            lockout_time = otp_record.created_at + timedelta(minutes=OTP_RETRY_LOCK_MINUTES)
            return jsonify({
                'error': f'Too many attempts. Try again after {lockout_time.strftime("%H:%M:%S")}'
            }), 429
        
        # Verify OTP
        if not verify_otp_hash(otp, otp_record.otp_hash):
            otp_record.attempts += 1
            db.session.commit()
            
            remaining_attempts = MAX_OTP_ATTEMPTS - otp_record.attempts
            return jsonify({
                'error': 'Invalid OTP',
                'remaining_attempts': max(0, remaining_attempts)
            }), 400
        
        logger.info(f"OTP verified successfully for user: {email}")
        
        return jsonify({
            'message': 'OTP verified successfully',
            'verified': True
        }), 200
    
    except Exception as e:
        logger.error(f"Error in verify_otp: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/reset-password', methods=['POST'])
@limiter.limit("5 per minute")
def reset_password():
    """
    Reset password with verified OTP
    POST /api/reset-password
    
    Request JSON:
    {
        "email": "user@example.com",
        "otp": "123456",
        "new_password": "securePassword123"
    }
    """
    try:
        data = request.get_json()
        
        # Validate input
        if not data or 'email' not in data or 'otp' not in data or 'new_password' not in data:
            return jsonify({
                'error': 'Email, OTP, and new password are required'
            }), 400
        
        email = data.get('email', '').strip().lower()
        otp = data.get('otp', '').strip()
        new_password = data.get('new_password', '')
        
        # Validate inputs
        if not email or '@' not in email:
            return jsonify({'error': 'Valid email is required'}), 400
        
        if not otp or len(otp) != OTP_LENGTH or not otp.isdigit():
            return jsonify({'error': f'OTP must be {OTP_LENGTH} digits'}), 400
        
        if not new_password or len(new_password) < MIN_PASSWORD_LENGTH:
            return jsonify({
                'error': f'Password must be at least {MIN_PASSWORD_LENGTH} characters'
            }), 400
        
        # Check password strength (optional but recommended)
        if not any(char.isupper() for char in new_password):
            return jsonify({
                'error': 'Password must contain at least one uppercase letter'
            }), 400
        
        if not any(char.isdigit() for char in new_password):
            return jsonify({
                'error': 'Password must contain at least one digit'
            }), 400
        
        # Get valid OTP record
        otp_record = get_valid_otp_record(email)
        
        if not otp_record:
            return jsonify({
                'error': 'No valid OTP found. Request a new one.'
            }), 400
        
        # Check if locked out
        if otp_record.is_locked_out():
            return jsonify({
                'error': 'Too many attempts. Please request a new OTP.'
            }), 429
        
        # Verify OTP
        if not verify_otp_hash(otp, otp_record.otp_hash):
            otp_record.attempts += 1
            db.session.commit()
            
            remaining_attempts = MAX_OTP_ATTEMPTS - otp_record.attempts
            return jsonify({
                'error': 'Invalid OTP',
                'remaining_attempts': max(0, remaining_attempts)
            }), 400
        
        # Get user
        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if new password is same as old password
        if check_password_hash(user.password, new_password):
            return jsonify({
                'error': 'New password cannot be the same as old password'
            }), 400
        
        # Update password
        user.password = generate_password_hash(new_password)
        user.updated_at = datetime.utcnow()
        
        # Mark OTP as used
        otp_record.is_used = True
        
        db.session.commit()
        
        logger.info(f"Password reset successfully for user: {email}")
        
        return jsonify({
            'message': 'Password reset successfully',
            'success': True
        }), 200
    
    except Exception as e:
        logger.error(f"Error in reset_password: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/resend-otp', methods=['POST'])
@limiter.limit("3 per minute")
def resend_otp():
    """
    Resend OTP to user's email
    POST /api/resend-otp
    
    Request JSON:
    {
        "email": "user@example.com"
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'email' not in data:
            return jsonify({'error': 'Email is required'}), 400
        
        email = data.get('email', '').strip().lower()
        
        # Get user
        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({
                'message': 'If an account exists, an OTP has been sent to your email'
            }), 200
        
        # Invalidate old OTPs
        old_otps = OTPRecord.query.filter_by(email=email, is_used=False).all()
        for old_otp in old_otps:
            old_otp.is_used = True
        db.session.commit()
        
        # Generate new OTP
        otp = generate_otp()
        otp_hash = hash_otp(otp)
        expires_at = datetime.utcnow() + timedelta(minutes=OTP_VALIDITY_MINUTES)
        
        # Create new OTP record
        otp_record = OTPRecord(
            email=email,
            otp_hash=otp_hash,
            expires_at=expires_at,
            attempts=0,
            is_used=False
        )
        db.session.add(otp_record)
        db.session.commit()
        
        # Send OTP
        email_sent = send_otp_email(email, otp, user.username)
        
        if not email_sent:
            db.session.delete(otp_record)
            db.session.commit()
            return jsonify({
                'error': 'Failed to send OTP email. Please try again later.'
            }), 500
        
        logger.info(f"OTP resent for user: {email}")
        
        return jsonify({
            'message': 'New OTP sent to your email',
            'expires_in': f'{OTP_VALIDITY_MINUTES} minutes'
        }), 200
    
    except Exception as e:
        logger.error(f"Error in resend_otp: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Internal server error'}), 500


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(429)
def ratelimit_handler(e):
    """Handle rate limit errors"""
    return jsonify({
        'error': 'Too many requests. Please try again later.',
        'retry_after': e.description
    }), 429


@app.errorhandler(404)
def not_found_handler(e):
    """Handle 404 errors"""
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error_handler(e):
    """Handle 500 errors"""
    logger.error(f"Internal server error: {str(e)}")
    return jsonify({'error': 'Internal server error'}), 500


# ============================================================================
# CLI COMMANDS
# ============================================================================

@app.cli.command()
def init_db():
    """Initialize the database"""
    db.create_all()
    print("Database initialized successfully!")


@app.cli.command()
def create_test_user():
    """Create a test user"""
    email = 'test@example.com'
    username = 'testuser'
    password = 'TestPassword123'
    
    if User.query.filter_by(email=email).first():
        print(f"User with email {email} already exists!")
        return
    
    user = User(
        email=email,
        username=username,
        password=generate_password_hash(password)
    )
    db.session.add(user)
    db.session.commit()
    print(f"Test user created successfully!")
    print(f"Email: {email}")
    print(f"Password: {password}")


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    app.run(
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000)),
        debug=os.getenv('FLASK_ENV', 'development') == 'development'
    )