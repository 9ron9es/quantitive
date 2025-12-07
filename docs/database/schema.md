# Database Schema Documentation

![Database Schema](../../images/database-schema.png)

**Complete Database Structure Documentation**
> 
> Every table, column, relationship, and constraint explained in detail.

---

## Database Architecture Overview

### **Database Design Philosophy**

The Quantitive platform uses a **relational database design** with the following principles:

1. **Normalization** - Third Normal Form (3NF)
2. **Data Integrity** - Foreign key constraints
3. **Scalability** - Optimized for growth
4. **Security** - Sensitive data protection
5. **Performance** - Indexed for fast queries

### **Database Relationship Diagram**

```mermaid
erDiagram
    users ||--o{ user_roles : has
    users ||--o{ user_subscriptions : subscribes
    users ||--o{ api_keys : owns
    users ||--o{ payments : makes
    
    roles ||--o{ user_roles : assigned
    
    subscription_plans ||--o{ user_subscriptions : defines
    subscription_plans ||--o{ payments : billed
    
    api_keys ||--o{ api_usage : tracks
    
    users {
        int id PK
        string email UK
        string username UK
        string password
        boolean active
        timestamp created_at
        timestamp last_login_at
    }
    
    roles {
        int id PK
        string name UK
        string description
    }
    
    user_roles {
        int user_id PK,FK
        int role_id PK,FK
    }
    
    subscription_plans {
        int id PK
        string name
        string tier
        decimal price
        string interval
        text description
        json features
        boolean is_active
        timestamp created_at
    }
    
    user_subscriptions {
        int id PK
        int user_id FK
        int plan_id FK
        string status
        timestamp start_date
        timestamp end_date
        boolean auto_renew
        string payment_method
        timestamp created_at
    }
    
    api_keys {
        int id PK
        int user_id FK
        string name
        string key_hash UK
        string tier_limit
        timestamp created_at
        timestamp expires_at
        timestamp last_used
        int usage_count
        boolean is_active
    }
    
    api_usage {
        int id PK
        int api_key_id FK
        string endpoint
        string method
        int status_code
        int response_time_ms
        string ip_address
        string user_agent
        timestamp created_at
    }
    
    payments {
        int id PK
        int user_id FK
        int subscription_id FK
        decimal amount
        string currency
        string payment_method
        string payment_id UK
        string status
        text description
        json payment_metadata
        timestamp created_at
    }
```

---

## User Management Tables

### **users** Table

Core user accounts table storing authentication and profile information.

```sql
-- File: simple_commercial_setup.py - Lines 85-95
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    username TEXT UNIQUE,
    password TEXT NOT NULL,
    active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login_at TIMESTAMP
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Unique user identifier |
| **email** | TEXT | UNIQUE, NOT NULL | User email address (login credential) |
| **username** | TEXT | UNIQUE | Display username (optional) |
| **password** | TEXT | NOT NULL | SHA-256 hashed password |
| **active** | BOOLEAN | DEFAULT 1 | Account status (1=active, 0=inactive) |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Account creation timestamp |
| **last_login_at** | TIMESTAMP | NULL | Last successful login time |

#### **Sample Data**

| id | email | username | password | active | created_at | last_login_at |
|----|-------|----------|----------|--------|------------|---------------|
| 1 | admin@quantitive.com | admin | [hash] | 1 | 2025-11-28 15:49:37 | NULL |
| 2 | demo@quantitive.com | demo | [hash] | 1 | 2025-11-28 15:49:37 | NULL |

#### **Security Notes**

- **Password Hashing**: Uses SHA-256 with salt (in production, use bcrypt)
- **Email Uniqueness**: Ensures no duplicate accounts
- **Soft Delete**: `active` flag allows deactivation without data loss

---

### **roles** Table

Defines user roles for permission management.

```sql
-- File: simple_commercial_setup.py - Lines 97-103
CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Unique role identifier |
| **name** | TEXT | UNIQUE, NOT NULL | Role name (admin, user, premium) |
| **description** | TEXT | NULL | Human-readable role description |

#### **Default Roles**

| id | name | description |
|----|------|-------------|
| 1 | admin | System administrator |
| 2 | user | Regular user |
| 3 | premium | Premium user |

#### **Permission Levels**

- **admin**: Full system access, user management, revenue viewing
- **user**: Standard trading features, API access
- **premium**: Enhanced features, higher API limits

---

### **user_roles** Table

Many-to-many relationship between users and roles.

```sql
-- File: simple_commercial_setup.py - Lines 105-109
CREATE TABLE IF NOT EXISTS user_roles (
    user_id INTEGER NOT NULL,
    role_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, role_id)
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **user_id** | INTEGER | NOT NULL, FOREIGN KEY → users.id | User identifier |
| **role_id** | INTEGER | NOT NULL, FOREIGN KEY → roles.id | Role identifier |

#### **Relationship Logic**

- **Composite Primary Key**: Ensures user can't have duplicate roles
- **Many-to-Many**: Users can have multiple roles
- **Flexible Permissions**: Easy to add new roles

---

## Subscription Management Tables

### **subscription_plans** Table

Defines available subscription plans and their features.

```sql
-- File: simple_commercial_setup.py - Lines 25-37
CREATE TABLE IF NOT EXISTS subscription_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    tier TEXT NOT NULL,
    price REAL NOT NULL,
    interval TEXT DEFAULT 'month',
    description TEXT,
    features TEXT,
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Plan identifier |
| **name** | TEXT | NOT NULL | Human-readable plan name |
| **tier** | TEXT | NOT NULL | System tier identifier (free, basic, premium, enterprise) |
| **price** | REAL | NOT NULL | Monthly price in USD |
| **interval** | TEXT | DEFAULT 'month' | Billing interval (month, year) |
| **description** | TEXT | NULL | Plan description |
| **features** | TEXT | NULL | JSON string of plan features |
| **is_active** | BOOLEAN | DEFAULT 1 | Plan availability (1=active, 0=inactive) |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Plan creation timestamp |

#### **Features JSON Structure**

```json
{
  "api_requests": 1000,
  "signals": "basic",
  "api_keys": 1,
  "backtest": "limited",
  "support": "community",
  "webhooks": 0
}
```

#### **Default Plans**

| id | name | tier | price | interval | description | features |
|----|------|------|-------|----------|-------------|----------|
| 1 | Free Tier | free | 0.0 | month | Perfect for getting started | {"api_requests": 1000, "signals": "basic", "api_keys": 1} |
| 2 | Basic Plan | basic | 29.99 | month | Great for casual traders | {"api_requests": 10000, "signals": "advanced", "api_keys": 3} |
| 3 | Premium Plan | premium | 99.99 | month | Professional trading tools | {"api_requests": 100000, "signals": "premium", "api_keys": 10} |
| 4 | Enterprise | enterprise | 499.99 | month | Institutional grade platform | {"api_requests": "unlimited", "signals": "institutional", "api_keys": "unlimited"} |

---

### **user_subscriptions** Table

Tracks active user subscriptions and billing status.

```sql
-- File: simple_commercial_setup.py - Lines 39-49
CREATE TABLE IF NOT EXISTS user_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plan_id INTEGER NOT NULL,
    status TEXT DEFAULT 'active',
    start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    end_date TIMESTAMP,
    auto_renew BOOLEAN DEFAULT 1,
    payment_method TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Subscription identifier |
| **user_id** | INTEGER | NOT NULL, FOREIGN KEY → users.id | User identifier |
| **plan_id** | INTEGER | NOT NULL, FOREIGN KEY → subscription_plans.id | Plan identifier |
| **status** | TEXT | DEFAULT 'active' | Subscription status (active, cancelled, expired) |
| **start_date** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Subscription start date |
| **end_date** | TIMESTAMP | NULL | Subscription end date (for fixed-term plans) |
| **auto_renew** | BOOLEAN | DEFAULT 1 | Auto-renewal setting |
| **payment_method** | TEXT | NULL | Payment method (stripe, paypal, etc.) |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Record creation timestamp |

#### **Subscription States**

| Status | Description | Business Logic |
|--------|-------------|----------------|
| **active** | Currently active | Full access to plan features |
| **cancelled** | Cancelled by user | Access until end of period |
| **expired** | Period ended | No access, upgrade required |
| **suspended** | Payment issue | Temporary access suspension |

---

## API Management Tables

### **api_keys** Table

Stores API keys for programmatic access.

```sql
-- File: simple_commercial_setup.py - Lines 51-61
CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    key_hash TEXT NOT NULL UNIQUE,
    tier_limit TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    last_used TIMESTAMP,
    usage_count INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT 1
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | API key identifier |
| **user_id** | INTEGER | NOT NULL, FOREIGN KEY → users.id | Owner user identifier |
| **name** | TEXT | NOT NULL | Human-readable key name |
| **key_hash** | TEXT | UNIQUE, NOT NULL | SHA-256 hash of API key |
| **tier_limit** | TEXT | NULL | Subscription tier at creation |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Key creation timestamp |
| **expires_at** | TIMESTAMP | NULL | Key expiration date |
| **last_used** | TIMESTAMP | NULL | Last successful API call |
| **usage_count** | INTEGER | DEFAULT 0 | Total API calls made |
| **is_active** | BOOLEAN | DEFAULT 1 | Key status (1=active, 0=revoked) |

#### **API Key Generation Process**

```python
# Planned API key generation
import secrets
import hashlib

def generate_api_key():
    """Generate secure API key"""
    return f"qt_{secrets.token_urlsafe(32)}"

def hash_api_key(api_key):
    """Hash API key for storage"""
    return hashlib.sha256(api_key.encode()).hexdigest()

# Example: qt_xJ4k9M2p8Q7vR3nT6wY1zA5bC9eF2gH6jK0lN3pQ7sT1uV4wX8yZ2
```

---

### **api_usage** Table

Tracks API usage for billing and analytics.

```sql
-- File: simple_commercial_setup.py - Lines 63-73
CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    api_key_id INTEGER NOT NULL,
    endpoint TEXT NOT NULL,
    method TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    response_time_ms INTEGER,
    ip_address TEXT,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Usage record identifier |
| **api_key_id** | INTEGER | NOT NULL, FOREIGN KEY → api_keys.id | API key identifier |
| **endpoint** | TEXT | NOT NULL | API endpoint called |
| **method** | TEXT | NOT NULL | HTTP method (GET, POST, etc.) |
| **status_code** | INTEGER | NOT NULL | HTTP response code |
| **response_time_ms** | INTEGER | NULL | Response time in milliseconds |
| **ip_address** | TEXT | NULL | Client IP address |
| **user_agent** | TEXT | NULL | Client user agent string |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Request timestamp |

#### **Usage Analytics**

This table enables:

- **Billing Calculation** - Count requests per period
- **Rate Limiting** - Enforce plan limits
- **Performance Monitoring** - Track response times
- **Security Analysis** - Detect unusual patterns

---

## Payment Management Tables

### **payments** Table

Records all payment transactions and billing events.

```sql
-- File: simple_commercial_setup.py - Lines 75-83
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subscription_id INTEGER,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'USD',
    payment_method TEXT NOT NULL,
    payment_id TEXT UNIQUE NOT NULL,
    status TEXT DEFAULT 'pending',
    description TEXT,
    payment_metadata TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### **Column Explanations**

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| **id** | INTEGER | PRIMARY KEY, AUTOINCREMENT | Payment identifier |
| **user_id** | INTEGER | NOT NULL, FOREIGN KEY → users.id | Payer user identifier |
| **subscription_id** | INTEGER | FOREIGN KEY → user_subscriptions.id | Related subscription |
| **amount** | REAL | NOT NULL | Payment amount |
| **currency** | TEXT | DEFAULT 'USD' | Currency code |
| **payment_method** | TEXT | NOT NULL | Payment processor (stripe, paypal) |
| **payment_id** | TEXT | UNIQUE, NOT NULL | Processor transaction ID |
| **status** | TEXT | DEFAULT 'pending' | Payment status |
| **description** | TEXT | NULL | Payment description |
| **payment_metadata** | TEXT | NULL | JSON metadata from processor |
| **created_at** | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Payment timestamp |

#### **Payment Status Flow**

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> succeeded: Payment completed
    pending --> failed: Payment declined
    pending --> cancelled: User cancelled
    succeeded --> refunded: Refund requested
    failed --> pending: Retry payment
    cancelled --> [*]
    refunded --> [*]
```

#### **Payment Metadata Example**

```json
{
  "stripe_charge_id": "ch_1A2b3C4d5e6f",
  "stripe_customer_id": "cus_7g8h9i0j1k",
  "card_brand": "visa",
  "card_last4": "4242",
  "billing_address": {
    "country": "US",
    "postal_code": "10001"
  }
}
```

---

## Database Performance

### **Indexing Strategy**

```sql
-- Recommended indexes for performance
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_api_keys_hash ON api_keys(key_hash);
CREATE INDEX idx_api_usage_created_at ON api_usage(created_at);
CREATE INDEX idx_api_usage_api_key_id ON api_usage(api_key_id);
CREATE INDEX idx_payments_user_id ON payments(user_id);
CREATE INDEX idx_payments_status ON payments(status);
CREATE INDEX idx_user_subscriptions_user_id ON user_subscriptions(user_id);
CREATE INDEX idx_user_subscriptions_status ON user_subscriptions(status);
```

### **Query Optimization**

#### **Common Queries and Their Optimizations**

```sql
-- 1. User Authentication (Optimized with email index)
SELECT id, password FROM users WHERE email = ? AND active = 1;

-- 2. API Key Validation (Optimized with key_hash index)
SELECT u.id, u.email, ak.tier_limit 
FROM api_keys ak 
JOIN users u ON ak.user_id = u.id 
WHERE ak.key_hash = ? AND ak.is_active = 1;

-- 3. Usage Counting (Optimized with created_at index)
SELECT COUNT(*) FROM api_usage 
WHERE api_key_id = ? AND created_at >= ?;

-- 4. Revenue Calculation (Optimized with status index)
SELECT SUM(amount) FROM payments 
WHERE status = 'succeeded' AND created_at >= ?;
```

---

## Security Considerations

### **Data Protection**

| Sensitive Data | Protection Method |
|-----------------|------------------|
| **Passwords** | SHA-256 hashing (upgrade to bcrypt) |
| **API Keys** | SHA-256 hashing, never stored in clear text |
| **Payment Data** | PCI compliance, tokenization |
| **Personal Info** | GDPR compliance, data minimization |

### **Access Control**

```sql
-- Row-level security example
CREATE VIEW active_users AS
SELECT id, email, username, created_at 
FROM users 
WHERE active = 1;

-- API usage view for billing
CREATE VIEW monthly_usage AS
SELECT 
    api_key_id,
    DATE(created_at) as date,
    COUNT(*) as request_count,
    AVG(response_time_ms) as avg_response_time
FROM api_usage 
GROUP BY api_key_id, DATE(created_at);
```

---

## Scaling Strategy

### **Database Growth Estimates**

| Table | Current Size | 1 Year Estimate | 5 Year Estimate |
|-------|--------------|-----------------|-----------------|
| **users** | 2 | 1,000 | 50,000 |
| **api_keys** | 0 | 2,000 | 100,000 |
| **api_usage** | 0 | 1M rows | 500M rows |
| **payments** | 0 | 12,000 | 600,000 |

### **Partitioning Strategy**

```sql
-- Partition api_usage by month for large datasets
CREATE TABLE api_usage (
    -- ... columns ...
) PARTITION BY RANGE (created_at);

CREATE TABLE api_usage_2025_12 PARTITION OF api_usage
FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');
```

---

## Migration Scripts

### **Version Control**

```sql
-- Migration version tracking
CREATE TABLE schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Example migration
INSERT INTO schema_migrations (version) VALUES ('001_create_users');
INSERT INTO schema_migrations (version) VALUES ('002_add_api_keys');
INSERT INTO schema_migrations (version) VALUES ('003_add_payments');
```

---

## Backup Strategy

### **Automated Backups**

```bash
#!/bin/bash
# backup_database.sh

DATE=$(date +%Y%m%d_%H%M%S)
DB_PATH="/home/adem/quantitive/data/trading.db"
BACKUP_DIR="/home/adem/quantitive/backups"

# Create backup
sqlite3 $DB_PATH ".backup $BACKUP_DIR/trading_$DATE.db"

# Compress old backups
find $BACKUP_DIR -name "*.db" -mtime +7 -exec gzip {} \;

# Keep only 30 days of backups
find $BACKUP_DIR -name "*.gz" -mtime +30 -delete
```

---

## 🧪 **Testing Database**

### **Test Data Generation**

```python
# test_data_generator.py
import sqlite3
import json
import random
from datetime import datetime, timedelta

def generate_test_users(count=100):
    """Generate test users for development"""
    users = []
    for i in range(count):
        users.append({
            'email': f'user{i+1}@test.com',
            'username': f'testuser{i+1}',
            'password': hashlib.sha256('test123'.encode()).hexdigest(),
            'active': random.choice([True, True, True, False])  # 75% active
        })
    return users

def generate_api_usage(user_count, days=30):
    """Generate realistic API usage patterns"""
    usage = []
    for day in range(days):
        date = datetime.now() - timedelta(days=day)
        for user_id in range(1, user_count + 1):
            # Simulate varying usage patterns
            daily_calls = random.randint(10, 1000)
            for call in range(daily_calls):
                usage.append({
                    'api_key_id': user_id,
                    'endpoint': random.choice(['/api/v1/signals', '/api/v1/market-data', '/api/v1/account']),
                    'method': 'GET',
                    'status_code': random.choices([200, 401, 429, 500], weights=[85, 5, 5, 5])[0],
                    'response_time_ms': random.randint(50, 500),
                    'created_at': (date + timedelta(hours=random.randint(0, 23))).isoformat()
                })
    return usage
```

---

## Next Steps

1. **Implement Indexes** - Add performance indexes
2. **Add Monitoring** - Database performance metrics
3. **Setup Backups** - Automated backup system
4. **Migrate to PostgreSQL** - Production-ready database
5. **Add Replication** - High availability setup

---

**Pro Tip**: The current SQLite database is perfect for development and small deployments. For production with >1000 users, migrate to PostgreSQL for better performance and features.

---

**File Reference**: `simple_commercial_setup.py` (Lines 25-95)  
**Database File**: `data/trading.db`  
**Last Updated**: November 28, 2025  
**Schema Version**: 1.0.0
