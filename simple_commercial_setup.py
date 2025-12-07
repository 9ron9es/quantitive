# simple_commercial_setup.py - Simple commercial setup using existing database
import sqlite3
import os
from pathlib import Path
import json

def setup_commercial_features():
    """Setup commercial features using existing database structure"""
    
    # Use existing database path
    db_path = "data/trading.db"
    
    # Ensure data directory exists
    os.makedirs("data", exist_ok=True)
    
    # Connect to existing database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("✅ Connected to existing database")
    
    # Create subscription plans table
    cursor.execute("""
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
        )
    """)
    
    # Create user_subscriptions table
    cursor.execute("""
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
        )
    """)
    
    # Create api_keys table
    cursor.execute("""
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
        )
    """)
    
    # Create api_usage table
    cursor.execute("""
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
        )
    """)
    
    # Create payments table
    cursor.execute("""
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
        )
    """)
    
    # Insert default subscription plans
    plans = [
        ('Free Tier', 'free', 0.00, 'month', 'Perfect for getting started with our trading signals', 
         json.dumps({'api_requests': 1000, 'signals': 'basic', 'api_keys': 1})),
        ('Basic Plan', 'basic', 29.99, 'month', 'Great for casual traders', 
         json.dumps({'api_requests': 10000, 'signals': 'advanced', 'api_keys': 3})),
        ('Premium Plan', 'premium', 99.99, 'month', 'Professional trading tools', 
         json.dumps({'api_requests': 100000, 'signals': 'premium', 'api_keys': 10})),
        ('Enterprise', 'enterprise', 499.99, 'month', 'Institutional grade platform', 
         json.dumps({'api_requests': 'unlimited', 'signals': 'institutional', 'api_keys': 'unlimited'}))
    ]
    
    cursor.executemany("""
        INSERT OR IGNORE INTO subscription_plans (name, tier, price, interval, description, features)
        VALUES (?, ?, ?, ?, ?, ?)
    """, plans)
    
    # Create users table for authentication if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE,
            password TEXT NOT NULL,
            active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login_at TIMESTAMP
        )
    """)
    
    # Create roles table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
    """)
    
    # Create user_roles junction table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_roles (
            user_id INTEGER NOT NULL,
            role_id INTEGER NOT NULL,
            PRIMARY KEY (user_id, role_id)
        )
    """)
    
    # Insert default roles
    cursor.executemany("""
        INSERT OR IGNORE INTO roles (name, description) VALUES (?, ?)
    """, [
        ('admin', 'System administrator'),
        ('user', 'Regular user'),
        ('premium', 'Premium user')
    ])
    
    # Create admin user (password: admin123)
    import hashlib
    admin_password = hashlib.sha256('admin123'.encode()).hexdigest()
    cursor.execute("""
        INSERT OR IGNORE INTO users (email, username, password, active) 
        VALUES (?, ?, ?, ?)
    """, ('admin@quantitive.com', 'admin', admin_password, 1))
    
    # Create demo user (password: demo123)
    demo_password = hashlib.sha256('demo123'.encode()).hexdigest()
    cursor.execute("""
        INSERT OR IGNORE INTO users (email, username, password, active) 
        VALUES (?, ?, ?, ?)
    """, ('demo@quantitive.com', 'demo', demo_password, 1))
    
    # Assign roles to users
    cursor.execute("""
        INSERT OR IGNORE INTO user_roles (user_id, role_id) 
        SELECT u.id, r.id FROM users u, roles r 
        WHERE u.email = 'admin@quantitive.com' AND r.name = 'admin'
    """)
    
    cursor.execute("""
        INSERT OR IGNORE INTO user_roles (user_id, role_id) 
        SELECT u.id, r.id FROM users u, roles r 
        WHERE u.email = 'demo@quantitive.com' AND r.name = 'user'
    """)
    
    # Give demo user a free subscription
    cursor.execute("""
        INSERT OR IGNORE INTO user_subscriptions (user_id, plan_id, status)
        SELECT u.id, p.id, 'active' FROM users u, subscription_plans p
        WHERE u.email = 'demo@quantitive.com' AND p.tier = 'free'
    """)
    
    conn.commit()
    conn.close()
    
    print("✅ Commercial database setup complete!")
    print("\nDefault login credentials:")
    print("Admin: admin@quantitive.com / admin123")
    print("Demo:  demo@quantitive.com / demo123")
    
    print("\n📊 Subscription Plans Created:")
    cursor = sqlite3.connect(db_path).cursor()
    cursor.execute("SELECT name, tier, price FROM subscription_plans ORDER BY price")
    for plan in cursor.fetchall():
        print(f"  {plan[0]} ({plan[1]}): ${plan[2]}/month")

if __name__ == '__main__':
    setup_commercial_features()
