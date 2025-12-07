# Monitoring and Logging Documentation

## Monitoring Overview

The Quantitive platform implements comprehensive monitoring to ensure reliability, performance, and security. The monitoring system tracks application health, user behavior, and business metrics.

## Monitoring Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Application    │    │   System        │    │   Business      │
│   Metrics        │    │   Metrics       │    │   Metrics       │
│                 │    │                 │    │                 │
│ • Response Time │    │ • CPU/Memory    │    │ • User Count    │
│ • Error Rate    │    │ • Disk I/O      │    │ • Revenue       │
│ • Throughput    │    │ • Network       │    │ • Conversion    │
│ • API Usage     │    │ • Uptime        │    │ • Retention     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────────────────────────────────────────────────┐
│                      Monitoring Stack                       │
│                                                             │
│ • Prometheus (Metrics Collection)                           │
│ • Grafana (Visualization)                                   │
│ • ELK Stack (Logging)                                       │
│ • Sentry (Error Tracking)                                   │
│ • Custom Health Checks                                       │
└─────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│   Alerting      │
│                 │
│ • Email Alerts  │
│ • Slack Webhooks│
│ • SMS Alerts    │
│ • Dashboard     │
└─────────────────┘
```

## Application Monitoring

### Health Check Endpoint

```python
# File: app.py - Health check implementation

@app.route('/health')
def health_check():
    """Comprehensive health check endpoint"""
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0',
        'checks': {}
    }
    
    # Database health check
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        conn.close()
        health_status['checks']['database'] = {
            'status': 'healthy',
            'response_time_ms': 15
        }
    except Exception as e:
        health_status['checks']['database'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        health_status['status'] = 'unhealthy'
    
    # External service health checks
    services = {
        'stripe': 'https://api.stripe.com/v1',
        'binance': 'https://api.binance.com/api/v3/ping'
    }
    
    for service, url in services.items():
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                health_status['checks'][service] = {
                    'status': 'healthy',
                    'response_time_ms': response.elapsed.total_seconds() * 1000
                }
            else:
                health_status['checks'][service] = {
                    'status': 'unhealthy',
                    'error': f'HTTP {response.status_code}'
                }
        except Exception as e:
            health_status['checks'][service] = {
                'status': 'unhealthy',
                'error': str(e)
            }
    
    # System resource checks
    try:
        import psutil
        
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        health_status['checks']['cpu'] = {
            'status': 'healthy' if cpu_percent < 80 else 'warning',
            'usage_percent': cpu_percent
        }
        
        # Memory usage
        memory = psutil.virtual_memory()
        health_status['checks']['memory'] = {
            'status': 'healthy' if memory.percent < 80 else 'warning',
            'usage_percent': memory.percent,
            'available_gb': memory.available / (1024**3)
        }
        
        # Disk usage
        disk = psutil.disk_usage('/')
        health_status['checks']['disk'] = {
            'status': 'healthy' if disk.percent < 80 else 'warning',
            'usage_percent': disk.percent,
            'free_gb': disk.free / (1024**3)
        }
        
    except Exception as e:
        health_status['checks']['system'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
    
    # Return appropriate status code
    status_code = 200 if health_status['status'] == 'healthy' else 503
    return jsonify(health_status), status_code
```

### Performance Monitoring

```python
# File: monitoring.py - Performance monitoring

import time
import logging
from functools import wraps
from flask import request, g
from prometheus_client import Counter, Histogram, Gauge, generate_latest

# Prometheus metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration')
ACTIVE_CONNECTIONS = Gauge('active_connections', 'Number of active connections')
API_USAGE = Counter('api_usage_total', 'API usage count', ['endpoint', 'api_key', 'status'])
DATABASE_CONNECTIONS = Gauge('database_connections', 'Active database connections')

def monitor_performance(func):
    """Monitor function performance"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        
        try:
            result = func(*args, **kwargs)
            status = 'success'
            
            # Record request metrics
            REQUEST_COUNT.labels(
                method=request.method,
                endpoint=request.endpoint,
                status='200'
            ).inc()
            
        except Exception as e:
            status = 'error'
            
            # Record error metrics
            REQUEST_COUNT.labels(
                method=request.method,
                endpoint=request.endpoint,
                status='500'
            ).inc()
            
            logging.error(f"Error in {func.__name__}: {str(e)}")
            raise
        finally:
            duration = time.time() - start_time
            
            # Record duration
            REQUEST_DURATION.observe(duration)
            
            # Log performance metrics
            logging.info(f"{func.__name__} - {status} - {duration:.3f}s")
        
        return result
    return wrapper

@app.before_request
def before_request():
    """Before request processing"""
    g.start_time = time.time()
    ACTIVE_CONNECTIONS.inc()

@app.after_request
def after_request(response):
    """After request processing"""
    duration = time.time() - g.start_time
    
    # Log request details
    logging.info(f"Request: {request.method} {request.url} - {response.status_code} - {duration:.3f}s")
    
    ACTIVE_CONNECTIONS.dec()
    return response

@app.route('/metrics')
def metrics():
    """Prometheus metrics endpoint"""
    return generate_latest()
```

### API Usage Monitoring

```python
# File: api_monitoring.py - API usage tracking

def track_api_usage(api_key_id, endpoint, status_code, response_time):
    """Track API usage for analytics and billing"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Record usage
        cursor.execute("""
            INSERT INTO api_usage 
            (api_key_id, endpoint, method, status_code, response_time_ms, ip_address, user_agent, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            api_key_id,
            endpoint,
            request.method,
            status_code,
            int(response_time * 1000),
            request.remote_addr,
            request.headers.get('User-Agent', ''),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        # Update Prometheus metrics
        API_USAGE.labels(
            endpoint=endpoint,
            api_key=str(api_key_id),
            status=str(status_code)
        ).inc()
        
    except Exception as e:
        logging.error(f"Usage tracking error: {e}")

def get_usage_statistics(api_key_id, period='24h'):
    """Get usage statistics for API key"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Determine time filter
        if period == '24h':
            time_filter = "created_at >= datetime('now', '-1 day')"
        elif period == '7d':
            time_filter = "created_at >= datetime('now', '-7 days')"
        elif period == '30d':
            time_filter = "created_at >= datetime('now', '-30 days')"
        else:
            time_filter = "1=1"
        
        # Get usage stats
        cursor.execute(f"""
            SELECT 
                COUNT(*) as total_requests,
                AVG(response_time_ms) as avg_response_time,
                COUNT(CASE WHEN status_code >= 400 THEN 1 END) as error_count,
                COUNT(DISTINCT endpoint) as unique_endpoints
            FROM api_usage 
            WHERE api_key_id = ? AND {time_filter}
        """, (api_key_id,))
        
        stats = cursor.fetchone()
        
        # Get endpoint breakdown
        cursor.execute(f"""
            SELECT endpoint, COUNT(*) as count
            FROM api_usage 
            WHERE api_key_id = ? AND {time_filter}
            GROUP BY endpoint
            ORDER BY count DESC
        """, (api_key_id,))
        
        endpoint_breakdown = cursor.fetchall()
        
        conn.close()
        
        return {
            'total_requests': stats[0] or 0,
            'avg_response_time_ms': round(stats[1] or 0, 2),
            'error_count': stats[2] or 0,
            'unique_endpoints': stats[3] or 0,
            'endpoint_breakdown': [
                {'endpoint': row[0], 'count': row[1]} 
                for row in endpoint_breakdown
            ]
        }
        
    except Exception as e:
        logging.error(f"Usage statistics error: {e}")
        return {}
```

## System Monitoring

### Resource Monitoring

```python
# File: system_monitoring.py - System resource monitoring

import psutil
import threading
import time

class SystemMonitor:
    def __init__(self):
        self.running = True
        self.monitor_thread = None
    
    def start(self):
        """Start system monitoring"""
        self.monitor_thread = threading.Thread(target=self.monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
    
    def stop(self):
        """Stop system monitoring"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join()
    
    def monitor_loop(self):
        """Main monitoring loop"""
        while self.running:
            try:
                # Collect system metrics
                metrics = self.collect_metrics()
                
                # Log metrics
                self.log_metrics(metrics)
                
                # Check thresholds and alert
                self.check_alerts(metrics)
                
                # Sleep for 30 seconds
                time.sleep(30)
                
            except Exception as e:
                logging.error(f"System monitoring error: {e}")
                time.sleep(30)
    
    def collect_metrics(self):
        """Collect system metrics"""
        metrics = {}
        
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        metrics['cpu'] = {
            'usage_percent': cpu_percent,
            'load_average': psutil.getloadavg()[0] if hasattr(psutil, 'getloadavg') else 0
        }
        
        # Memory metrics
        memory = psutil.virtual_memory()
        metrics['memory'] = {
            'total_gb': memory.total / (1024**3),
            'available_gb': memory.available / (1024**3),
            'usage_percent': memory.percent,
            'used_gb': memory.used / (1024**3)
        }
        
        # Disk metrics
        disk = psutil.disk_usage('/')
        metrics['disk'] = {
            'total_gb': disk.total / (1024**3),
            'free_gb': disk.free / (1024**3),
            'usage_percent': disk.percent,
            'used_gb': disk.used / (1024**3)
        }
        
        # Network metrics
        network = psutil.net_io_counters()
        metrics['network'] = {
            'bytes_sent': network.bytes_sent,
            'bytes_recv': network.bytes_recv,
            'packets_sent': network.packets_sent,
            'packets_recv': network.packets_recv
        }
        
        # Process metrics
        process = psutil.Process()
        metrics['process'] = {
            'cpu_percent': process.cpu_percent(),
            'memory_mb': process.memory_info().rss / (1024**2),
            'memory_percent': process.memory_percent(),
            'num_threads': process.num_threads(),
            'file_descriptors': process.num_fds() if hasattr(process, 'num_fds') else 0
        }
        
        return metrics
    
    def log_metrics(self, metrics):
        """Log metrics to file"""
        timestamp = datetime.now().isoformat()
        
        for category, values in metrics.items():
            for metric, value in values.items():
                logging.info(f"METRIC {category}.{metric}={value} {timestamp}")
    
    def check_alerts(self, metrics):
        """Check alert thresholds"""
        alerts = []
        
        # CPU alerts
        if metrics['cpu']['usage_percent'] > 80:
            alerts.append({
                'type': 'cpu_high',
                'severity': 'warning' if metrics['cpu']['usage_percent'] < 90 else 'critical',
                'message': f"CPU usage is {metrics['cpu']['usage_percent']}%"
            })
        
        # Memory alerts
        if metrics['memory']['usage_percent'] > 80:
            alerts.append({
                'type': 'memory_high',
                'severity': 'warning' if metrics['memory']['usage_percent'] < 90 else 'critical',
                'message': f"Memory usage is {metrics['memory']['usage_percent']}%"
            })
        
        # Disk alerts
        if metrics['disk']['usage_percent'] > 80:
            alerts.append({
                'type': 'disk_high',
                'severity': 'warning' if metrics['disk']['usage_percent'] < 90 else 'critical',
                'message': f"Disk usage is {metrics['disk']['usage_percent']}%"
            })
        
        # Send alerts
        for alert in alerts:
            self.send_alert(alert)
    
    def send_alert(self, alert):
        """Send alert notification"""
        logging.warning(f"ALERT {alert['type']}: {alert['message']}")
        
        # Send to external monitoring service
        # Example: Slack webhook, email, SMS
        pass

# Initialize system monitor
system_monitor = SystemMonitor()
system_monitor.start()
```

### Database Monitoring

```python
# File: database_monitoring.py - Database performance monitoring

def monitor_database_performance():
    """Monitor database performance metrics"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Get database size
        cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
        db_size = cursor.fetchone()[0]
        
        # Get table sizes
        cursor.execute("""
            SELECT name, COUNT(*) as row_count
            FROM sqlite_master 
            WHERE type='table'
        """)
        tables = cursor.fetchall()
        
        # Get slow queries (if using PostgreSQL)
        # cursor.execute("SELECT query, mean_time, calls FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10")
        
        conn.close()
        
        metrics = {
            'database_size_bytes': db_size,
            'table_counts': {table[0]: table[1] for table in tables}
        }
        
        logging.info(f"Database metrics: {metrics}")
        return metrics
        
    except Exception as e:
        logging.error(f"Database monitoring error: {e}")
        return {}

def check_database_health():
    """Check database health and integrity"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Check database integrity
        cursor.execute("PRAGMA integrity_check")
        integrity_result = cursor.fetchone()[0]
        
        # Check foreign key constraints
        cursor.execute("PRAGMA foreign_key_check")
        fk_violations = cursor.fetchall()
        
        # Check table structure
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        conn.close()
        
        health = {
            'integrity_check': integrity_result == 'ok',
            'foreign_key_violations': len(fk_violations),
            'table_count': len(tables),
            'tables': tables
        }
        
        return health
        
    except Exception as e:
        logging.error(f"Database health check error: {e}")
        return {'error': str(e)}
```

## Logging System

### Logging Configuration

```python
# File: logging_config.py - Comprehensive logging setup

import logging
import logging.handlers
import os
from datetime import datetime

def setup_logging():
    """Setup comprehensive logging system"""
    
    # Create logs directory
    os.makedirs('logs', exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    )
    
    simple_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # File handlers
    # Main application log
    app_handler = logging.handlers.RotatingFileHandler(
        'logs/app.log',
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    app_handler.setFormatter(detailed_formatter)
    app_handler.setLevel(logging.INFO)
    
    # Error log
    error_handler = logging.handlers.RotatingFileHandler(
        'logs/error.log',
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    error_handler.setFormatter(detailed_formatter)
    error_handler.setLevel(logging.ERROR)
    
    # Access log
    access_handler = logging.handlers.RotatingFileHandler(
        'logs/access.log',
        maxBytes=50*1024*1024,  # 50MB
        backupCount=10
    )
    access_handler.setFormatter(simple_formatter)
    access_handler.setLevel(logging.INFO)
    
    # API log
    api_handler = logging.handlers.RotatingFileHandler(
        'logs/api.log',
        maxBytes=20*1024*1024,  # 20MB
        backupCount=5
    )
    api_handler.setFormatter(detailed_formatter)
    api_handler.setLevel(logging.INFO)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(simple_formatter)
    console_handler.setLevel(logging.INFO)
    
    # Add handlers to root logger
    root_logger.addHandler(app_handler)
    root_logger.addHandler(error_handler)
    root_logger.addHandler(console_handler)
    
    # Create specific loggers
    access_logger = logging.getLogger('access')
    access_logger.addHandler(access_handler)
    access_logger.propagate = False
    
    api_logger = logging.getLogger('api')
    api_logger.addHandler(api_handler)
    api_logger.propagate = False
    
    return root_logger

class RequestLogger:
    """Logger for HTTP requests"""
    
    def __init__(self):
        self.logger = logging.getLogger('access')
    
    def log_request(self, method, url, status_code, response_time, user_id=None, api_key=None):
        """Log HTTP request"""
        log_data = {
            'method': method,
            'url': url,
            'status_code': status_code,
            'response_time_ms': int(response_time * 1000),
            'timestamp': datetime.now().isoformat()
        }
        
        if user_id:
            log_data['user_id'] = user_id
        
        if api_key:
            log_data['api_key'] = api_key[:8] + '...'  # Log partial API key
        
        self.logger.info(f"HTTP {method} {url} - {status_code} - {response_time:.3f}s")
    
    def log_api_request(self, endpoint, api_key_id, status_code, response_time):
        """Log API request"""
        api_logger = logging.getLogger('api')
        api_logger.info(
            f"API {endpoint} - Key:{api_key_id} - {status_code} - {response_time:.3f}s"
        )

class SecurityLogger:
    """Logger for security events"""
    
    def __init__(self):
        self.logger = logging.getLogger('security')
        
        # Security log handler
        security_handler = logging.handlers.RotatingFileHandler(
            'logs/security.log',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=10
        )
        security_handler.setFormatter(logging.Formatter(
            '%(asctime)s - SECURITY - %(levelname)s - %(message)s'
        ))
        self.logger.addHandler(security_handler)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
    
    def log_login_attempt(self, email, success, ip_address, user_agent):
        """Log login attempt"""
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(f"LOGIN_{status} - Email:{email} - IP:{ip_address} - UA:{user_agent}")
    
    def log_api_key_usage(self, api_key_id, endpoint, success, ip_address):
        """Log API key usage"""
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(f"API_KEY_{status} - Key:{api_key_id} - Endpoint:{endpoint} - IP:{ip_address}")
    
    def log_suspicious_activity(self, event_type, details, severity='warning'):
        """Log suspicious activity"""
        self.logger.warning(f"SUSPICIOUS_{event_type} - {details}")
    
    def log_security_event(self, event_type, details):
        """Log security event"""
        self.logger.info(f"SECURITY_{event_type} - {details}")

# Initialize loggers
setup_logging()
request_logger = RequestLogger()
security_logger = SecurityLogger()
```

### Structured Logging

```python
# File: structured_logging.py - Structured JSON logging

import json
import logging
from datetime import datetime

class StructuredLogger:
    """Structured JSON logger for better parsing and analysis"""
    
    def __init__(self, name):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # JSON formatter
        self.formatter = logging.Formatter('%(message)s')
        
        # File handler
        handler = logging.handlers.RotatingFileHandler(
            f'logs/{name}.json',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        handler.setFormatter(self.formatter)
        self.logger.addHandler(handler)
    
    def log(self, level, event, data=None, **kwargs):
        """Log structured event"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'level': level,
            'event': event,
            'data': data or {},
            **kwargs
        }
        
        getattr(self.logger, level)(json.dumps(log_entry))
    
    def info(self, event, data=None, **kwargs):
        """Log info event"""
        self.log('INFO', event, data, **kwargs)
    
    def warning(self, event, data=None, **kwargs):
        """Log warning event"""
        self.log('WARNING', event, data, **kwargs)
    
    def error(self, event, data=None, **kwargs):
        """Log error event"""
        self.log('ERROR', event, data, **kwargs)

# Usage examples
business_logger = StructuredLogger('business')

def log_user_registration(user_id, email, plan):
    """Log user registration event"""
    business_logger.info('user_registered', {
        'user_id': user_id,
        'email': email,
        'plan': plan,
        'source': 'web'
    })

def log_subscription_change(user_id, old_plan, new_plan):
    """Log subscription change event"""
    business_logger.info('subscription_changed', {
        'user_id': user_id,
        'old_plan': old_plan,
        'new_plan': new_plan
    })

def log_payment_processed(user_id, amount, payment_method, status):
    """Log payment processed event"""
    business_logger.info('payment_processed', {
        'user_id': user_id,
        'amount': amount,
        'payment_method': payment_method,
        'status': status
    })
```

## Alerting System

### Alert Configuration

```python
# File: alerting.py - Alert management system

import smtplib
import requests
from email.mime.text import MimeText
from datetime import datetime, timedelta

class AlertManager:
    """Manage alert notifications"""
    
    def __init__(self):
        self.alert_rules = self.load_alert_rules()
        self.alert_history = []
    
    def load_alert_rules(self):
        """Load alert rules configuration"""
        return {
            'cpu_usage': {
                'threshold': 80,
                'severity': 'warning',
                'duration': 300,  # 5 minutes
                'channels': ['email', 'slack']
            },
            'memory_usage': {
                'threshold': 85,
                'severity': 'critical',
                'duration': 180,  # 3 minutes
                'channels': ['email', 'slack', 'sms']
            },
            'disk_usage': {
                'threshold': 90,
                'severity': 'critical',
                'duration': 60,   # 1 minute
                'channels': ['email', 'slack', 'sms']
            },
            'error_rate': {
                'threshold': 5.0,  # 5% error rate
                'severity': 'warning',
                'duration': 600,  # 10 minutes
                'channels': ['email', 'slack']
            },
            'response_time': {
                'threshold': 2000,  # 2 seconds
                'severity': 'warning',
                'duration': 300,   # 5 minutes
                'channels': ['email']
            }
        }
    
    def check_alerts(self, metrics):
        """Check metrics against alert rules"""
        alerts = []
        
        for rule_name, rule in self.alert_rules.items():
            if rule_name in metrics:
                value = metrics[rule_name]
                threshold = rule['threshold']
                
                if value > threshold:
                    alert = {
                        'rule': rule_name,
                        'value': value,
                        'threshold': threshold,
                        'severity': rule['severity'],
                        'timestamp': datetime.now().isoformat(),
                        'channels': rule['channels']
                    }
                    
                    # Check if alert should be sent (cooldown period)
                    if self.should_send_alert(alert):
                        alerts.append(alert)
                        self.send_alert(alert)
        
        return alerts
    
    def should_send_alert(self, alert):
        """Check if alert should be sent (cooldown logic)"""
        # Check if similar alert was sent recently
        cooldown_period = timedelta(minutes=30)  # 30 minute cooldown
        
        for recent_alert in self.alert_history:
            if (recent_alert['rule'] == alert['rule'] and 
                datetime.fromisoformat(recent_alert['timestamp']) > 
                datetime.now() - cooldown_period):
                return False
        
        # Add to history and send
        self.alert_history.append(alert)
        self.alert_history = [
            alert for alert in self.alert_history 
            if datetime.fromisoformat(alert['timestamp']) > datetime.now() - timedelta(hours=24)
        ]
        
        return True
    
    def send_alert(self, alert):
        """Send alert through configured channels"""
        for channel in alert['channels']:
            try:
                if channel == 'email':
                    self.send_email_alert(alert)
                elif channel == 'slack':
                    self.send_slack_alert(alert)
                elif channel == 'sms':
                    self.send_sms_alert(alert)
            except Exception as e:
                logging.error(f"Failed to send {channel} alert: {e}")
    
    def send_email_alert(self, alert):
        """Send email alert"""
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_user = os.getenv('SMTP_USER')
        smtp_password = os.getenv('SMTP_PASSWORD')
        recipient = os.getenv('ALERT_EMAIL', 'admin@quantitive.com')
        
        subject = f"Quantitive Alert: {alert['rule']} - {alert['severity'].upper()}"
        
        body = f"""
Alert Details:
- Rule: {alert['rule']}
- Severity: {alert['severity']}
- Value: {alert['value']}
- Threshold: {alert['threshold']}
- Time: {alert['timestamp']}

Please check the system and take appropriate action.
        """.strip()
        
        msg = MimeText(body)
        msg['Subject'] = subject
        msg['From'] = smtp_user
        msg['To'] = recipient
        
        try:
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
            
            logging.info(f"Email alert sent for {alert['rule']}")
            
        except Exception as e:
            logging.error(f"Failed to send email alert: {e}")
    
    def send_slack_alert(self, alert):
        """Send Slack webhook alert"""
        webhook_url = os.getenv('SLACK_WEBHOOK_URL')
        
        if not webhook_url:
            logging.warning("Slack webhook URL not configured")
            return
        
        color = {
            'warning': 'warning',
            'critical': 'danger',
            'info': 'good'
        }.get(alert['severity'], 'warning')
        
        payload = {
            'attachments': [{
                'color': color,
                'title': f"Quantitive Alert: {alert['rule']}",
                'fields': [
                    {'title': 'Severity', 'value': alert['severity'], 'short': True},
                    {'title': 'Value', 'value': str(alert['value']), 'short': True},
                    {'title': 'Threshold', 'value': str(alert['threshold']), 'short': True},
                    {'title': 'Time', 'value': alert['timestamp'], 'short': True}
                ],
                'footer': 'Quantitive Monitoring',
                'ts': int(datetime.now().timestamp())
            }]
        }
        
        try:
            response = requests.post(webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            
            logging.info(f"Slack alert sent for {alert['rule']}")
            
        except Exception as e:
            logging.error(f"Failed to send Slack alert: {e}")
    
    def send_sms_alert(self, alert):
        """Send SMS alert (using Twilio or similar)"""
        # Implementation depends on SMS service
        # Example using Twilio
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        from_number = os.getenv('TWILIO_FROM_NUMBER')
        to_number = os.getenv('ALERT_PHONE_NUMBER')
        
        if not all([account_sid, auth_token, from_number, to_number]):
            logging.warning("SMS configuration incomplete")
            return
        
        try:
            from twilio.rest import Client
            
            client = Client(account_sid, auth_token)
            
            message = client.messages.create(
                body=f"Quantitive Alert: {alert['rule']} - {alert['severity']} - Value: {alert['value']}",
                from_=from_number,
                to=to_number
            )
            
            logging.info(f"SMS alert sent for {alert['rule']}: {message.sid}")
            
        except ImportError:
            logging.error("Twilio library not installed")
        except Exception as e:
            logging.error(f"Failed to send SMS alert: {e}")

# Initialize alert manager
alert_manager = AlertManager()
```

## Grafana Dashboards

### Dashboard Configuration

```json
{
  "dashboard": {
    "title": "Quantitive Platform Overview",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(http_requests_total[5m])",
            "legendFormat": "{{method}} {{endpoint}}"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0}
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          },
          {
            "expr": "histogram_quantile(0.50, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "50th percentile"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0}
      },
      {
        "title": "Error Rate",
        "type": "singlestat",
        "targets": [
          {
            "expr": "rate(http_requests_total{status=~\"5..\"}[5m]) / rate(http_requests_total[5m]) * 100",
            "legendFormat": "Error Rate %"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 0, "y": 8}
      },
      {
        "title": "Active Connections",
        "type": "singlestat",
        "targets": [
          {
            "expr": "active_connections",
            "legendFormat": "Active Connections"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 6, "y": 8}
      },
      {
        "title": "API Usage by Endpoint",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(api_usage_total[5m])",
            "legendFormat": "{{endpoint}}"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 12}
      },
      {
        "title": "System Resources",
        "type": "graph",
        "targets": [
          {
            "expr": "cpu_usage_percent",
            "legendFormat": "CPU %"
          },
          {
            "expr": "memory_usage_percent",
            "legendFormat": "Memory %"
          },
          {
            "expr": "disk_usage_percent",
            "legendFormat": "Disk %"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 12}
      }
    ],
    "time": {"from": "now-1h", "to": "now"},
    "refresh": "30s"
  }
}
```

## Log Analysis

### Log Analysis Scripts

```python
# File: log_analysis.py - Log analysis and reporting

import re
import json
from collections import defaultdict, Counter
from datetime import datetime, timedelta

class LogAnalyzer:
    """Analyze log files for insights and patterns"""
    
    def __init__(self, log_file):
        self.log_file = log_file
    
    def analyze_access_patterns(self, hours=24):
        """Analyze access patterns"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        patterns = {
            'requests_per_hour': defaultdict(int),
            'top_endpoints': Counter(),
            'top_ips': Counter(),
            'status_codes': Counter(),
            'response_times': [],
            'error_requests': []
        }
        
        with open(self.log_file, 'r') as f:
            for line in f:
                # Parse log line (adjust regex based on log format)
                match = re.match(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}).*HTTP (\w+) (\S+) (\d{3}) (\d+\.\d+)s', line)
                
                if match:
                    timestamp_str, method, url, status, response_time = match.groups()
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                    
                    if timestamp >= cutoff_time:
                        hour_key = timestamp.strftime('%Y-%m-%d %H:00')
                        patterns['requests_per_hour'][hour_key] += 1
                        patterns['top_endpoints'][url] += 1
                        patterns['status_codes'][status] += 1
                        patterns['response_times'].append(float(response_time))
                        
                        if status.startswith('5'):
                            patterns['error_requests'].append({
                                'timestamp': timestamp_str,
                                'method': method,
                                'url': url,
                                'status': status,
                                'response_time': response_time
                            })
        
        # Calculate statistics
        if patterns['response_times']:
            patterns['avg_response_time'] = sum(patterns['response_times']) / len(patterns['response_times'])
            patterns['max_response_time'] = max(patterns['response_times'])
            patterns['min_response_time'] = min(patterns['response_times'])
        
        return patterns
    
    def analyze_errors(self, hours=24):
        """Analyze error patterns"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        errors = []
        
        with open(self.log_file, 'r') as f:
            for line in f:
                if 'ERROR' in line:
                    # Parse error log line
                    match = re.match(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}).*ERROR (.*)', line)
                    
                    if match:
                        timestamp_str, error_message = match.groups()
                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                        
                        if timestamp >= cutoff_time:
                            errors.append({
                                'timestamp': timestamp_str,
                                'message': error_message.strip()
                            })
        
        return errors
    
    def generate_report(self, hours=24):
        """Generate comprehensive analysis report"""
        access_patterns = self.analyze_access_patterns(hours)
        errors = self.analyze_errors(hours)
        
        report = {
            'period_hours': hours,
            'summary': {
                'total_requests': sum(access_patterns['requests_per_hour'].values()),
                'unique_endpoints': len(access_patterns['top_endpoints']),
                'error_count': len(errors),
                'avg_response_time': access_patterns.get('avg_response_time', 0)
            },
            'top_endpoints': access_patterns['top_endpoints'].most_common(10),
            'status_code_distribution': dict(access_patterns['status_codes']),
            'recent_errors': errors[-10:],  # Last 10 errors
            'peak_hour': max(access_patterns['requests_per_hour'].items(), key=lambda x: x[1]) if access_patterns['requests_per_hour'] else None
        }
        
        return report

# Usage example
if __name__ == "__main__":
    analyzer = LogAnalyzer('logs/access.log')
    report = analyzer.generate_report(24)
    
    print("Access Analysis Report:")
    print(f"Total Requests: {report['summary']['total_requests']}")
    print(f"Unique Endpoints: {report['summary']['unique_endpoints']}")
    print(f"Error Count: {report['summary']['error_count']}")
    print(f"Average Response Time: {report['summary']['avg_response_time']:.3f}s")
    
    print("\nTop Endpoints:")
    for endpoint, count in report['top_endpoints']:
        print(f"  {endpoint}: {count}")
```

## Monitoring Best Practices

### Key Performance Indicators (KPIs)

| Category | Metric | Target | Alert Threshold |
|----------|--------|--------|-----------------|
| **Performance** | Response Time (95th percentile) | < 200ms | > 500ms |
| **Performance** | Throughput | > 1000 req/min | < 500 req/min |
| **Availability** | Uptime | > 99.9% | < 99.5% |
| **Error Rate** | HTTP 5xx Rate | < 0.1% | > 1% |
| **Resources** | CPU Usage | < 70% | > 85% |
| **Resources** | Memory Usage | < 80% | > 90% |
| **Resources** | Disk Usage | < 80% | > 90% |
| **Business** | Active Users | Growing | Declining |
| **Business** | API Usage | Within limits | Near limits |

### Monitoring Checklist

- [ ] **Health Checks**: Comprehensive endpoint health monitoring
- [ ] **Performance Metrics**: Response times, throughput, error rates
- [ ] **Resource Monitoring**: CPU, memory, disk, network
- [ ] **Business Metrics**: User activity, revenue, conversions
- [ ] **Security Monitoring**: Failed logins, suspicious activity
- [ ] **Log Aggregation**: Centralized log collection and analysis
- [ ] **Alerting**: Multi-channel alert notifications
- [ ] **Dashboards**: Real-time visualization of key metrics
- [ ] **Backup Monitoring**: Database backup verification
- [ ] **Dependency Monitoring**: External service availability

This comprehensive monitoring system ensures the Quantitive platform remains reliable, performant, and secure while providing valuable insights into system behavior and business performance.
