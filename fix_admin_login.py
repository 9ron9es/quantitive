#!/usr/bin/env python3
"""
Script to fix admin login issues.
Creates or updates admin user with correct password hashing.
"""
import sqlite3
import hashlib
import os
from pathlib import Path

def fix_admin_user():
    """Create or update admin user with SHA-256 hashed password"""
    db_path = Path('data/trading.db')
    
    if not db_path.exists():
        print("❌ Database not found. Please run database initialization first.")
        print("   Try: python simple_commercial_setup.py")
        return False
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # Check if users table exists
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='users'
    """)
    if not cursor.fetchone():
        print("❌ Users table not found. Please run database initialization first.")
        conn.close()
        return False
    
    # Admin credentials
    admin_email = 'admin@quantitive.com'
    admin_username = 'admin'
    admin_password = 'admin123'
    admin_password_hash = hashlib.sha256(admin_password.encode()).hexdigest()
    
    # Check if admin user exists
    cursor.execute("SELECT id, email, password FROM users WHERE email = ?", (admin_email,))
    existing_user = cursor.fetchone()
    
    if existing_user:
        # Update existing user
        cursor.execute("""
            UPDATE users 
            SET password = ?, username = ?, active = 1 
            WHERE email = ?
        """, (admin_password_hash, admin_username, admin_email))
        print(f"✅ Updated admin user: {admin_email}")
    else:
        # Create new admin user
        cursor.execute("""
            INSERT INTO users (email, username, password, active) 
            VALUES (?, ?, ?, ?)
        """, (admin_email, admin_username, admin_password_hash, 1))
        print(f"✅ Created admin user: {admin_email}")
    
    # Ensure admin has admin role
    # First, check if roles table exists
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='roles'
    """)
    if cursor.fetchone():
        # Get or create admin role
        cursor.execute("SELECT id FROM roles WHERE name = 'admin'")
        admin_role = cursor.fetchone()
        
        if admin_role:
            role_id = admin_role[0]
            # Get user ID
            cursor.execute("SELECT id FROM users WHERE email = ?", (admin_email,))
            user_id = cursor.fetchone()[0]
            
            # Check if user_roles table exists
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='user_roles'
            """)
            if cursor.fetchone():
                # Assign admin role
                cursor.execute("""
                    INSERT OR IGNORE INTO user_roles (user_id, role_id) 
                    VALUES (?, ?)
                """, (user_id, role_id))
                print(f"✅ Assigned admin role to {admin_email}")
    
    conn.commit()
    conn.close()
    
    print("\n✅ Admin user fixed!")
    print(f"   Email: {admin_email}")
    print(f"   Password: {admin_password}")
    print("\nYou can now login with these credentials.")
    
    return True

if __name__ == '__main__':
    print("🔧 Fixing admin login...")
    print("=" * 50)
    fix_admin_user()

