# Deployment Guide

![Deployment Architecture](../../images/deployment-architecture.png)

**Complete Platform Deployment Documentation**
> 
> Every step, command, configuration, and requirement explained in detail.

---

## Deployment Overview

### **Deployment Options**

| Option | Complexity | Cost | Scalability | Best For |
|--------|------------|------|-------------|----------|
| **Development** | ⭐ Low | $0 | Limited | Testing & development |
| **Staging** | ⭐⭐ Medium | $$ | Medium | Pre-production testing |
| **Production** | ⭐⭐⭐ High | $$$ | High | Live commercial platform |

### **Deployment Architecture**

```mermaid
graph TB
    A[Users] --> B[Load Balancer]
    B --> C[Web Server 1]
    B --> D[Web Server 2]
    C --> E[Application Server]
    D --> E
    E --> F[Database]
    E --> G[Cache]
    E --> H[File Storage]
    
    subgraph "Monitoring"
        I[Logs]
        J[Metrics]
        K[Alerts]
    end
    
    C --> I
    D --> I
    E --> J
    F --> K
```

---

## Development Setup

### **Prerequisites**

| Requirement | Version | Purpose |
|-------------|---------|---------|
| **Python** | 3.13+ | Backend runtime |
| **Node.js** | 18+ | Frontend build tools (optional) |
| **Git** | 2.30+ | Version control |
| **SQLite** | 3.35+ | Development database |
| **Redis** | 6.0+ | Caching (optional) |

### **Step-by-Step Development Setup**

#### **Step 1: Clone Repository**

```bash
# Clone the platform
git clone <your-repo-url> quantitive
cd quantitive

# Verify structure
ls -la
# Should show: app.py, templates/, static/, docs/, etc.
```

#### **Step 2: Create Virtual Environment**

```bash
# Create Python virtual environment
python3 -m venv venv

# Activate environment
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Verify activation
which python  # Should show venv path
```

#### **Step 3: Install Dependencies**

```bash
# Install required packages
pip install flask flask-sqlalchemy flask-security flask-cors
pip install pandas numpy requests
pip install waitress  # Production server
pip install python-dotenv  # Environment variables

# Verify installation
pip list | grep -E "(flask|pandas|waitress)"
```

#### **Step 4: Environment Configuration**

```bash
# Create environment file
cat > .env << EOF
# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=development
SECRET_KEY=your-secret-key-here

# Database Configuration
DATABASE_URL=sqlite:///data/trading.db

# API Keys (for production)
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLIC_KEY=pk_test_...

# External APIs
BINANCE_API_KEY=your-binance-key
ALPHA_VANTAGE_KEY=your-alpha-vantage-key

# Server Configuration
HOST=0.0.0.0
PORT=5000
DEBUG=True
EOF
```

#### **Step 5: Initialize Database**

```bash
# Create data directory
mkdir -p data

# Run database setup
python3 simple_commercial_setup.py

# Verify database creation
ls -la data/
# Should show: trading.db

# Check database contents
python3 view_database.py
```

#### **Step 6: Start Development Server**

```bash
# Start the application
python3 app.py

# Alternative using Flask CLI
flask run --host=0.0.0.0 --port=5000

# Verify server is running
curl http://localhost:5000
```

#### **Step 7: Access Development Platform**

| URL | Purpose | Credentials |
|-----|---------|-------------|
| `http://localhost:5000` | Landing page | Public |
| `http://localhost:5000/login` | Login | demo@quantitive.com / demo123 |
| `http://localhost:5000/dashboard` | Trading dashboard | Login required |
| `http://localhost:5000/pricing` | Pricing plans | Public |
| `http://localhost:5000/api-docs` | API documentation | Public |
| `http://localhost:5000/admin` | Admin panel | admin@quantitive.com / admin123 |

---

## Production Setup

### **Production Prerequisites**

| Component | Recommended | Minimum |
|-----------|-------------|----------|
| **CPU** | 4 cores | 2 cores |
| **RAM** | 8GB | 4GB |
| **Storage** | 50GB SSD | 20GB SSD |
| **OS** | Ubuntu 22.04 LTS | Ubuntu 20.04 LTS |
| **Database** | PostgreSQL 14+ | PostgreSQL 12+ |
| **Web Server** | Nginx | Nginx |
| **Application Server** | Gunicorn | Waitress |
| **SSL Certificate** | Let's Encrypt | Self-signed |

### **Production Server Setup**

#### **Step 1: Server Preparation**

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y python3 python3-pip python3-venv
sudo apt install -y nginx postgresql postgresql-contrib
sudo apt install -y redis-server supervisor
sudo apt install -y certbot python3-certbot-nginx

# Create application user
sudo useradd -m -s /bin/bash quantitive
sudo usermod -aG sudo quantitive
```

#### **Step 2: Application Deployment**

```bash
# Switch to application user
sudo su - quantitive

# Clone repository
git clone <your-repo-url> /home/quantitive/app
cd /home/quantitive/app

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install production dependencies
pip install -r requirements.txt
pip install gunicorn psycopg2-binary

# Create production environment file
cat > .env << EOF
FLASK_APP=app.py
FLASK_ENV=production
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')

# Production Database
DATABASE_URL=postgresql://quantitive:password@localhost/quantitive_db

# Production Configuration
HOST=127.0.0.1
PORT=8000
DEBUG=False
EOF
```

#### **Step 3: PostgreSQL Database Setup**

```bash
# Switch to postgres user
sudo su - postgres

# Create database and user
createuser quantitive
createdb quantitive_db
psql -c "ALTER USER quantitive PASSWORD 'secure_password';"
psql -c "GRANT ALL PRIVILEGES ON DATABASE quantitive_db TO quantitive;"

# Exit back to quantitive user
exit

# Test database connection
psql postgresql://quantitive:secure_password@localhost/quantitive_db -c "\l"
```

#### **Step 4: Database Migration**

```bash
# Convert SQLite to PostgreSQL (one-time migration)
python3 migrate_to_postgres.py

# Or initialize fresh PostgreSQL database
python3 init_postgres_db.py

# Verify database
python3 view_database.py
```

#### **Step 5: Gunicorn Configuration**

```bash
# Create Gunicorn config file
cat > gunicorn.conf.py << EOF
# Gunicorn configuration
bind = "127.0.0.1:8000"
workers = 4
worker_class = "sync"
worker_connections = 1000
timeout = 30
keepalive = 2
max_requests = 1000
max_requests_jitter = 100
preload_app = True

# Logging
accesslog = "/var/log/quantitive/access.log"
errorlog = "/var/log/quantitive/error.log"
loglevel = "info"

# Process naming
proc_name = "quantitive"

# Server mechanics
daemon = False
user = "quantitive"
group = "quantitive"
tmp_upload_dir = None

# SSL
keyfile = None
certfile = None
EOF

# Create log directory
sudo mkdir -p /var/log/quantitive
sudo chown quantitive:quantitive /var/log/quantitive
```

#### **Step 6: Supervisor Configuration**

```bash
# Create supervisor config
sudo tee /etc/supervisor/conf.d/quantitive.conf << EOF
[program:quantitive]
command=/home/quantitive/app/venv/bin/gunicorn -c gunicorn.conf.py app:app
directory=/home/quantitive/app
user=quantitive
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/quantitive/supervisor.log
environment=PATH="/home/quantitive/app/venv/bin"
EOF

# Reload supervisor
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start quantitive

# Check status
sudo supervisorctl status quantitive
```

#### **Step 7: Nginx Configuration**

```bash
# Create Nginx config
sudo tee /etc/nginx/sites-available/quantitive << EOF
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;
    
    # Redirect to HTTPS
    return 301 https://\$server_name\$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com www.your-domain.com;
    
    # SSL Configuration
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;
    ssl_prefer_server_ciphers off;
    
    # Security Headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";
    
    # Application Proxy
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
    
    # Static Files
    location /static/ {
        alias /home/quantitive/app/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # API Rate Limiting
    location /api/ {
        limit_req zone=api burst=20 nodelay;
        proxy_pass http://127.0.0.1:8000;
    }
    
    # Health Check
    location /health {
        access_log off;
        proxy_pass http://127.0.0.1:8000;
    }
}

# Rate Limiting
http {
    limit_req_zone \$binary_remote_addr zone=api:10m rate=10r/s;
}
EOF

# Enable site
sudo ln -s /etc/nginx/sites-available/quantitive /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

#### **Step 8: SSL Certificate Setup**

```bash
# Obtain SSL certificate
sudo certbot --nginx -d your-domain.com -d www.your-domain.com

# Test auto-renewal
sudo certbot renew --dry-run

# Setup auto-renewal cron job
sudo crontab -e
# Add: 0 12 * * * /usr/bin/certbot renew --quiet
```

---

## Security Hardening

### **System Security**

```bash
# Configure firewall
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw status

# Disable password authentication
sudo sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo systemctl restart ssh

# Install fail2ban
sudo apt install fail2ban
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

### **Application Security**

```python
# File: security_config.py

import os
from flask import Flask
from flask_talisman import Talisman

def configure_security(app: Flask):
    """Configure security headers and policies"""
    
    # CSP Configuration
    csp = {
        'default-src': "'self'",
        'script-src': [
            "'self'",
            "'unsafe-inline'",  # For development
            'https://cdn.jsdelivr.net',
            'https://unpkg.com'
        ],
        'style-src': [
            "'self'",
            "'unsafe-inline'",
            'https://cdn.jsdelivr.net'
        ],
        'img-src': [
            "'self'",
            'data:',
            'https:'
        ],
        'connect-src': [
            "'self'",
            'https://api.stripe.com'
        ]
    }
    
    # Security Headers
    Talisman(app, 
        force_https=app.config.get('FORCE_HTTPS', False),
        strict_transport_security=True,
        content_security_policy=csp,
        referrer_policy='strict-origin-when-cross-origin',
        feature_policy={
            'geolocation': "'none'",
            'camera': "'none'",
            'microphone': "'none'"
        }
    )
    
    # Session Security
    app.config.update(
        SESSION_COOKIE_SECURE=app.config.get('FORCE_HTTPS', False),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        PERMANENT_SESSION_LIFETIME=3600  # 1 hour
    )
```

### **Database Security**

```sql
-- Database security setup
-- Create read-only user for analytics
CREATE USER analytics WITH PASSWORD 'secure_password';
GRANT CONNECT ON DATABASE quantitive_db TO analytics;
GRANT USAGE ON SCHEMA public TO analytics;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analytics;

-- Create limited API user
CREATE USER api_user WITH PASSWORD 'secure_password';
GRANT CONNECT ON DATABASE quantitive_db TO api_user;
GRANT USAGE ON SCHEMA public TO api_user;
GRANT SELECT, INSERT, UPDATE ON specific_tables TO api_user;

-- Revoke unnecessary permissions
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON DATABASE quantitive_db FROM PUBLIC;
```

---

## Monitoring & Logging

### **Application Monitoring**

```python
# File: monitoring.py

import logging
import time
from functools import wraps
from flask import request, g

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/quantitive/app.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def monitor_performance(func):
    """Monitor function performance"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        
        try:
            result = func(*args, **kwargs)
            status = 'success'
        except Exception as e:
            status = 'error'
            logger.error(f"Error in {func.__name__}: {str(e)}")
            raise
        finally:
            duration = time.time() - start_time
            
            # Log performance metrics
            logger.info(f"{func.__name__} - {status} - {duration:.3f}s")
            
            # Send to monitoring service (optional)
            send_metrics(func.__name__, duration, status)
        
        return result
    return wrapper

def send_metrics(func_name, duration, status):
    """Send metrics to monitoring service"""
    # Integration with Prometheus, DataDog, etc.
    pass

# Request logging
@app.before_request
def log_request_info():
    g.start_time = time.time()
    logger.info(f"Request: {request.method} {request.url}")

@app.after_request
def log_response_info(response):
    duration = time.time() - g.start_time
    logger.info(f"Response: {response.status_code} - {duration:.3f}s")
    return response
```

### **Health Check Endpoint**

```python
# File: app.py - Health check

@app.route('/health')
def health_check():
    """Comprehensive health check"""
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0',
        'checks': {}
    }
    
    # Database health
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        conn.close()
        health_status['checks']['database'] = 'healthy'
    except Exception as e:
        health_status['checks']['database'] = f'unhealthy: {str(e)}'
        health_status['status'] = 'unhealthy'
    
    # External service health
    try:
        response = requests.get('https://api.stripe.com/v1', timeout=5)
        health_status['checks']['stripe'] = 'healthy'
    except Exception as e:
        health_status['checks']['stripe'] = f'unhealthy: {str(e)}'
    
    # Return appropriate status code
    status_code = 200 if health_status['status'] == 'healthy' else 503
    return jsonify(health_status), status_code
```

### **Log Rotation**

```bash
# Configure log rotation
sudo tee /etc/logrotate.d/quantitive << EOF
/var/log/quantitive/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 quantitive quantitive
    postrotate
        systemctl reload supervisor
    endscript
}
EOF
```

---

## Continuous Deployment

### **GitHub Actions CI/CD**

```yaml
# File: .github/workflows/deploy.yml

name: Deploy to Production

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.13'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest pytest-cov
    
    - name: Run tests
      run: |
        pytest tests/ --cov=app --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3

  deploy:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Deploy to server
      uses: appleboy/ssh-action@v0.1.5
      with:
        host: ${{ secrets.HOST }}
        username: ${{ secrets.USERNAME }}
        key: ${{ secrets.SSH_KEY }}
        script: |
          cd /home/quantitive/app
          git pull origin main
          source venv/bin/activate
          pip install -r requirements.txt
          sudo supervisorctl restart quantitive
```

### **Database Migration Script**

```python
# File: migrate.py

import sqlite3
import psycopg2
from psycopg2.extras import RealDictCursor
import pandas as pd

def migrate_sqlite_to_postgres():
    """Migrate data from SQLite to PostgreSQL"""
    
    # SQLite connection
    sqlite_conn = sqlite3.connect('data/trading.db')
    
    # PostgreSQL connection
    pg_conn = psycopg2.connect(
        "postgresql://quantitive:password@localhost/quantitive_db"
    )
    pg_cursor = pg_conn.cursor()
    
    # Migration mapping
    tables = [
        'users', 'roles', 'user_roles', 'subscription_plans',
        'user_subscriptions', 'api_keys', 'api_usage', 'payments'
    ]
    
    for table in tables:
        # Read from SQLite
        df = pd.read_sql_query(f"SELECT * FROM {table}", sqlite_conn)
        
        # Write to PostgreSQL
        for _, row in df.iterrows():
            columns = row.index.tolist()
            values = row.values.tolist()
            placeholders = ', '.join(['%s'] * len(columns))
            
            query = f"""
                INSERT INTO {table} ({', '.join(columns)})
                VALUES ({placeholders})
                ON CONFLICT DO NOTHING
            """
            
            pg_cursor.execute(query, values)
        
        pg_conn.commit()
        print(f"Migrated {len(df)} rows from {table}")
    
    pg_conn.close()
    sqlite_conn.close()
    print("Migration completed successfully!")

if __name__ == "__main__":
    migrate_sqlite_to_postgres()
```

---

## Troubleshooting

### **Common Issues & Solutions**

#### **Database Connection Issues**

```bash
# Check PostgreSQL status
sudo systemctl status postgresql

# Check connection
psql -U quantitive -d quantitive_db -c "\l"

# Reset password if needed
sudo -u postgres psql -c "ALTER USER quantitive PASSWORD 'new_password';"
```

#### **Application Not Starting**

```bash
# Check supervisor status
sudo supervisorctl status quantitive

# View logs
sudo tail -f /var/log/quantitive/error.log

# Restart application
sudo supervisorctl restart quantitive

# Check Gunicorn processes
ps aux | grep gunicorn
```

#### **Nginx Configuration Issues**

```bash
# Test Nginx configuration
sudo nginx -t

# Check Nginx status
sudo systemctl status nginx

# View Nginx logs
sudo tail -f /var/log/nginx/error.log

# Reload Nginx
sudo systemctl reload nginx
```

#### **SSL Certificate Issues**

```bash
# Check certificate status
sudo certbot certificates

# Renew certificate manually
sudo certbot renew

# Test Nginx SSL configuration
openssl s_client -connect your-domain.com:443
```

### **Performance Issues**

```bash
# Check system resources
htop
df -h
free -h

# Check application performance
sudo tail -f /var/log/quantitive/access.log | grep -v "200"

# Database performance
sudo -u postgres psql -d quantitive_db -c "
    SELECT query, calls, total_time, mean_time 
    FROM pg_stat_statements 
    ORDER BY total_time DESC 
    LIMIT 10;"
```

---

## Scaling Strategy

### **Horizontal Scaling**

```yaml
# docker-compose.yml for scaling

version: '3.8'

services:
  app:
    build: .
    replicas: 3
    environment:
      - DATABASE_URL=postgresql://user:pass@db:5432/quantitive
    depends_on:
      - db
      - redis
  
  db:
    image: postgres:14
    environment:
      POSTGRES_DB: quantitive
      POSTGRES_USER: quantitive
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
  
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
  
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/ssl/certs
    depends_on:
      - app

volumes:
  postgres_data:
  redis_data:
```

### **Database Scaling**

```sql
-- Read replica setup
CREATE USER replica WITH PASSWORD 'secure_password';
GRANT CONNECT ON DATABASE quantitive_db TO replica;
GRANT USAGE ON SCHEMA public TO replica;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO replica;

-- Partitioning for large tables
CREATE TABLE api_usage (
    id SERIAL,
    api_key_id INTEGER,
    endpoint TEXT,
    created_at TIMESTAMP
) PARTITION BY RANGE (created_at);

CREATE TABLE api_usage_2025_12 PARTITION OF api_usage
FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');
```

---

## Production Checklist

### **Pre-Launch Checklist**

- [ ] **Security Audit** completed
- [ ] **SSL Certificate** installed and valid
- [ ] **Database Backup** strategy implemented
- [ ] **Monitoring** configured and tested
- [ ] **Load Testing** completed
- [ ] **Error Handling** verified
- [ ] **Performance Optimization** done
- [ ] **Domain Configuration** complete
- [ ] **Email Service** configured
- [ ] **Payment Gateway** tested
- [ ] **Legal Pages** (Privacy, Terms) added
- [ ] **SEO Optimization** completed

### **Post-Launch Monitoring**

```bash
# Daily health checks
#!/bin/bash
# health_check.sh

# Check application health
curl -f http://localhost:8000/health || exit 1

# Check database connectivity
pg_isready -h localhost -p 5432 || exit 1

# Check disk space
df / | awk 'NR==2 {print $5}' | sed 's/%//' | while read usage; do
    if [ $usage -gt 80 ]; then
        echo "Disk usage critical: ${usage}%"
        exit 1
    fi
done

# Check memory usage
free | awk 'NR==2{printf "%.0f", $3*100/$2}' | while read usage; do
    if [ $usage -gt 90 ]; then
        echo "Memory usage critical: ${usage}%"
        exit 1
    fi
done

echo "All systems healthy"
```

---

## Next Steps

1. **Setup Production Server** - Follow production guide
2. **Configure Monitoring** - Implement comprehensive monitoring
3. **Setup Backups** - Automated backup strategy
4. **Performance Testing** - Load test the platform
5. **Security Audit** - Professional security assessment

---

**Pro Tip**: Start with a staging environment that mirrors production. Test everything thoroughly before going live.

---

**File References**: 
- `app.py` (Main application)
- `gunicorn.conf.py` (Server configuration)
- `nginx.conf` (Web server configuration)
- `.env` (Environment variables)

**Last Updated**: November 28, 2025  
**Deployment Version**: 1.0.0
