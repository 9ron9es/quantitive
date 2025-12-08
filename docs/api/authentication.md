# Authentication System Documentation

## Authentication Overview

The Quantitive platform implements a **dual authentication system**:

1. **Web Authentication**: Session-based login for web interface
2. **API Authentication**: Token-based authentication for API access

## Web Authentication System

### Session-Based Authentication Flow

```
User Login → Credential Verification → Session Creation → Protected Access
     ↓                ↓                     ↓                  ↓
Login Form → Database Query → Session Token → Route Protection
```

### Implementation Details

#### Login Route Implementation

```python
# File: app.py - Lines 1764-1809

@app.route('/login', methods=['POST'])
def login():
    """Handle user login with email/password authentication"""
    try:
        # Extract credentials from form
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Query database for user
        import sqlite3
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, password FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()
        
        # Verify password using SHA-256 hashing
        if user and user[2] == hashlib.sha256(password.encode()).hexdigest():
            # Create session
            session['user_id'] = user[0]
            session['user_email'] = user[1]
            return redirect('/dashboard')
        else:
            # Return error on invalid credentials
            return render_template('login.html', error='Invalid email or password')
            
    except Exception as e:
        return render_template('login.html', error='Login failed. Please try again.')
```

#### Session Management

```python
# Session configuration in app.py

app.secret_key = os.urandom(24)  # Secure random key

# Session security settings
app.config.update(
    SESSION_COOKIE_SECURE=True,      # HTTPS only in production
    SESSION_COOKIE_HTTPONLY=True,    # Prevent XSS
    SESSION_COOKIE_SAMESITE='Lax',   # CSRF protection
    PERMANENT_SESSION_LIFETIME=3600  # 1 hour session
)
```

#### Route Protection Decorator

```python
# File: app.py - Lines 542-549

def login_required(f):
    """Decorator to protect routes requiring authentication"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check if user is logged in (session exists)
        if 'user_id' not in session:
            # Redirect to login page if not authenticated
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated_function
```

#### Protected Route Example

```python
@app.route('/dashboard')
@login_required  # This decorator ensures user is logged in
def dashboard_page():
    """Dashboard page - requires login"""
    return render_template('dashboard.html')
```

### User Registration Process

```python
# Planned user registration implementation

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Handle new user registration"""
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        username = request.form.get('username')
        
        # Validate input
        if not email or not password or len(password) < 8:
            return render_template('register.html', error='Invalid input')
        
        try:
            conn = sqlite3.connect('data/trading.db')
            cursor = conn.cursor()
            
            # Check if user already exists
            cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
            if cursor.fetchone():
                return render_template('register.html', error='Email already exists')
            
            # Create new user
            hashed_password = hashlib.sha256(password.encode()).hexdigest()
            cursor.execute("""
                INSERT INTO users (email, username, password, active, created_at)
                VALUES (?, ?, ?, 1, ?)
            """, (email, username, hashed_password, datetime.now().isoformat()))
            
            # Assign default user role
            user_id = cursor.lastrowid
            cursor.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, 2)", (user_id,))
            
            conn.commit()
            conn.close()
            
            # Auto-login after registration
            session['user_id'] = user_id
            session['user_email'] = email
            
            return redirect('/dashboard')
            
        except Exception as e:
            return render_template('register.html', error=f'Registration failed: {str(e)}')
    
    return render_template('register.html')
```

### Password Security

#### Current Implementation
```python
# SHA-256 hashing (upgrade to bcrypt recommended)
import hashlib

def hash_password(password):
    """Hash password for storage"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    """Verify password against hash"""
    return hash_password(password) == hashed
```

#### Recommended Enhancement (bcrypt)
```python
import bcrypt

def hash_password_bcrypt(password):
    """Hash password using bcrypt (recommended)"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt)

def verify_password_bcrypt(password, hashed):
    """Verify bcrypt password"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed)
```

## API Authentication System

### API Key Authentication Flow

```
API Request → Key Validation → Rate Limit Check → Business Logic → Response
      ↓               ↓                ↓              ↓           ↓
API Key Header → Database Query → Usage Tracking → Processing → JSON Response
```

### API Key Structure

```python
# API key format: qt_[32_random_characters]
# Example: qt_xJ4k9M2p8Q7vR3nT6wY1zA5bC9eF2gH6jK0lN3pQ7sT1uV4wX8yZ2

import secrets
import hashlib

def generate_api_key():
    """Generate secure API key"""
    return f"qt_{secrets.token_urlsafe(32)}"

def hash_api_key(api_key):
    """Hash API key for secure storage"""
    return hashlib.sha256(api_key.encode()).hexdigest()
```

### API Key Validation

```python
# Planned API key validation implementation

def validate_api_key(api_key):
    """Validate API key and return user information"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Hash the provided key for comparison
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        # Query for active API key
        cursor.execute("""
            SELECT u.id, u.email, ak.tier_limit, ak.usage_count, ak.expires_at
            FROM api_keys ak 
            JOIN users u ON ak.user_id = u.id 
            WHERE ak.key_hash = ? AND ak.is_active = 1
        """, (key_hash,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return None
        
        user_id, email, tier_limit, usage_count, expires_at = result
        
        # Check if key is expired
        if expires_at and datetime.fromisoformat(expires_at) < datetime.now():
            return None
        
        return {
            'user_id': user_id,
            'email': email,
            'tier_limit': tier_limit,
            'usage_count': usage_count,
            'expires_at': expires_at
        }
        
    except Exception as e:
        print(f"API key validation error: {e}")
        return None
```

### API Key Management

#### Create API Key

```python
@app.route('/api/keys', methods=['POST'])
@login_required
def create_api_key():
    """Create new API key for authenticated user"""
    try:
        user_id = session['user_id']
        name = request.json.get('name', 'Default Key')
        tier_limit = request.json.get('tier_limit', 'basic')
        
        # Generate API key
        api_key = generate_api_key()
        key_hash = hash_api_key(api_key)
        
        # Store in database
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO api_keys (user_id, name, key_hash, tier_limit, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, name, key_hash, tier_limit, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'api_key': api_key,  # Only return once during creation
            'name': name,
            'tier_limit': tier_limit
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
```

#### List API Keys

```python
@app.route('/api/keys', methods=['GET'])
@login_required
def list_api_keys():
    """List user's API keys"""
    try:
        user_id = session['user_id']
        
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, tier_limit, created_at, last_used, usage_count, is_active
            FROM api_keys WHERE user_id = ?
            ORDER BY created_at DESC
        """, (user_id,))
        
        keys = cursor.fetchall()
        conn.close()
        
        api_keys = []
        for key in keys:
            api_keys.append({
                'id': key[0],
                'name': key[1],
                'tier_limit': key[2],
                'created_at': key[3],
                'last_used': key[4],
                'usage_count': key[5],
                'is_active': key[6]
            })
        
        return jsonify({
            'success': True,
            'api_keys': api_keys
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
```

#### Revoke API Key

```python
@app.route('/api/keys/<int:key_id>', methods=['DELETE'])
@login_required
def revoke_api_key(key_id):
    """Revoke API key"""
    try:
        user_id = session['user_id']
        
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE api_keys SET is_active = 0 
            WHERE id = ? AND user_id = ?
        """, (key_id, user_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'API key revoked successfully'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
```

## Authorization System

### Role-Based Access Control (RBAC)

#### Database Schema

```sql
-- Roles table
CREATE TABLE roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT
);

-- User roles (many-to-many)
CREATE TABLE user_roles (
    user_id INTEGER NOT NULL,
    role_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, role_id)
);
```

#### Default Roles

| Role | Description | Permissions |
|------|-------------|-------------|
| admin | System administrator | Full system access |
| user | Regular user | Trading features, API access |
| premium | Premium user | Enhanced features, higher limits |

#### Permission Checking

```python
def has_role(user_id, role_name):
    """Check if user has specific role"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM user_roles ur
            JOIN roles r ON ur.role_id = r.id
            WHERE ur.user_id = ? AND r.name = ?
        """, (user_id, role_name))
        
        result = cursor.fetchone()
        conn.close()
        
        return result is not None
        
    except Exception as e:
        print(f"Role check error: {e}")
        return False

def require_role(role_name):
    """Decorator to require specific role"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect('/login')
            
            if not has_role(session['user_id'], role_name):
                return render_template('error.html', message='Insufficient permissions'), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator
```

#### Admin-Only Routes

```python
@app.route('/admin')
@require_role('admin')
def admin_dashboard():
    """Admin dashboard - admin role required"""
    # Admin functionality here
    return render_template('admin/dashboard.html')
```

## Security Best Practices

### Session Security

```python
# Secure session configuration
app.config.update(
    SESSION_COOKIE_SECURE=True,      # HTTPS only
    SESSION_COOKIE_HTTPONLY=True,    # Prevent XSS
    SESSION_COOKIE_SAMESITE='Lax',   # CSRF protection
    PERMANENT_SESSION_LIFETIME=3600, # 1 hour timeout
    SESSION_COOKIE_DOMAIN='.yourdomain.com'  # Subdomain security
)
```

### CSRF Protection

```python
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect(app)

# Include CSRF token in forms
<form method="POST">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <!-- other form fields -->
</form>
```

### Input Validation

```python
from werkzeug.utils import secure_filename
import re

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_password(password):
    """Validate password strength"""
    if len(password) < 8:
        return False
    if not re.search(r'[A-Z]', password):
        return False
    if not re.search(r'[a-z]', password):
        return False
    if not re.search(r'\d', password):
        return False
    return True

def sanitize_input(input_string):
    """Sanitize user input"""
    return secure_filename(input_string.strip())
```

### Rate Limiting

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Apply rate limiting to routes
@app.route('/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    # Login logic
    pass

@app.route('/api/v1/signals')
@limiter.limit("100 per hour")
def api_signals():
    # API logic
    pass
```

## Error Handling

### Authentication Errors

```python
@app.errorhandler(401)
def unauthorized(error):
    """Handle unauthorized access"""
    if request.path.startswith('/api/'):
        return jsonify({
            'success': False,
            'error': 'Authentication required',
            'error_code': 'AUTH_REQUIRED'
        }), 401
    else:
        return redirect('/login')

@app.errorhandler(403)
def forbidden(error):
    """Handle insufficient permissions"""
    if request.path.startswith('/api/'):
        return jsonify({
            'success': False,
            'error': 'Insufficient permissions',
            'error_code': 'INSUFFICIENT_PERMISSIONS'
        }), 403
    else:
        return render_template('error.html', message='Access denied'), 403
```

### Session Management

```python
@app.route('/logout')
def logout():
    """Handle logout"""
    session.clear()
    return redirect('/')

# Session timeout handling
@app.before_request
def check_session_timeout():
    """Check if session has expired"""
    if 'user_id' in session:
        last_activity = session.get('last_activity')
        if last_activity:
            last_activity = datetime.fromisoformat(last_activity)
            if datetime.now() - last_activity > timedelta(hours=1):
                session.clear()
                return redirect('/login')
        
        # Update last activity
        session['last_activity'] = datetime.now().isoformat()
```

## Monitoring and Logging

### Authentication Events

```python
import logging

auth_logger = logging.getLogger('authentication')

def log_auth_event(event_type, user_id, details=None):
    """Log authentication events"""
    auth_logger.info(f"Auth Event: {event_type} - User: {user_id} - Details: {details}")

# Usage in login route
if user and user[2] == hashlib.sha256(password.encode()).hexdigest():
    log_auth_event('LOGIN_SUCCESS', user[0], {'email': email})
    # ... rest of login logic
else:
    log_auth_event('LOGIN_FAILED', None, {'email': email, 'reason': 'invalid_password'})
```

### Security Monitoring

```python
def detect_suspicious_activity(user_id, event_type):
    """Detect suspicious authentication patterns"""
    # Check for multiple failed logins
    # Check for unusual IP addresses
    # Check for rapid API usage
    # Alert on suspicious patterns
    pass

@app.before_request
def security_monitoring():
    """Monitor requests for security issues"""
    # Log failed authentication attempts
    # Detect brute force attacks
    # Monitor API key usage patterns
    pass
```

## Testing Authentication

### Test Cases

```python
import unittest
import hashlib

class TestAuthentication(unittest.TestCase):
    
    def setUp(self):
        """Set up test environment"""
        self.app = app.test_client()
        self.app.secret_key = 'test-secret'
    
    def test_login_success(self):
        """Test successful login"""
        response = self.app.post('/login', data={
            'email': 'demo@quantitive.com',
            'password': 'demo123'
        })
        self.assertEqual(response.status_code, 302)  # Redirect to dashboard
    
    def test_login_failure(self):
        """Test failed login"""
        response = self.app.post('/login', data={
            'email': 'demo@quantitive.com',
            'password': 'wrongpassword'
        })
        self.assertIn(b'Invalid email or password', response.data)
    
    def test_protected_route_without_login(self):
        """Test accessing protected route without login"""
        response = self.app.get('/dashboard')
        self.assertEqual(response.status_code, 302)  # Redirect to login
    
    def test_api_key_validation(self):
        """Test API key validation"""
        # Test valid API key
        # Test invalid API key
        # Test expired API key
        pass

if __name__ == '__main__':
    unittest.main()
```

## Future Enhancements

### OAuth Integration

```python
# Planned OAuth integration
from authlib.integrations.flask_client import OAuth

oauth = OAuth(app)

google = oauth.register(
    name='google',
    client_id=os.getenv('GOOGLE_CLIENT_ID'),
    client_secret=os.getenv('GOOGLE_CLIENT_SECRET'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

@app.route('/login/google')
def login_google():
    redirect_uri = url_for('authorize_google', _external=True)
    return oauth.google.authorize_redirect(redirect_uri)
```

### Two-Factor Authentication

```python
# Planned 2FA implementation
import pyotp

def setup_2fa(user_id):
    """Setup two-factor authentication for user"""
    secret = pyotp.random_base32()
    # Store secret for user
    return secret

def verify_2fa(user_id, token):
    """Verify 2FA token"""
    secret = get_user_2fa_secret(user_id)
    totp = pyotp.TOTP(secret)
    return totp.verify(token)
```

### Advanced Security Features

1. **IP Whitelisting**: Restrict API access to specific IP ranges
2. **Device Fingerprinting**: Track and verify user devices
3. **Behavioral Analytics**: Detect anomalous usage patterns
4. **Zero Trust Architecture**: Verify every request, not just authentication

This authentication system provides a secure foundation for both web and API access while maintaining usability and performance.
