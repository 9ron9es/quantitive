#!/usr/bin/env python3
# view_database.py - View your commercial database

import sqlite3
import json
from datetime import datetime

def view_database():
    """View your commercial database contents"""
    
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        print("🗄️  YOUR COMMERCIAL DATABASE")
        print("=" * 50)
        
        # Show all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        print(f"📋 Tables found: {len(tables)}")
        for table in tables:
            print(f"   - {table[0]}")
        
        print("\n👥 USERS:")
        cursor.execute("SELECT id, email, username, active FROM users")
        users = cursor.fetchall()
        for user in users:
            status = "✅ Active" if user[3] else "❌ Inactive"
            print(f"   ID: {user[0]} | Email: {user[1]} | Username: {user[2]} | {status}")
        
        print("\n🎭 ROLES:")
        cursor.execute("SELECT id, name, description FROM roles")
        roles = cursor.fetchall()
        for role in roles:
            print(f"   ID: {role[0]} | Role: {role[1]} | {role[2]}")
        
        print("\n👥 USER ROLES:")
        cursor.execute("""
            SELECT u.email, r.name 
            FROM users u 
            JOIN user_roles ur ON u.id = ur.user_id 
            JOIN roles r ON ur.role_id = r.id
        """)
        user_roles = cursor.fetchall()
        for user_role in user_roles:
            print(f"   {user_role[0]} → {user_role[1]}")
        
        print("\n💰 SUBSCRIPTION PLANS:")
        cursor.execute("SELECT id, name, tier, price, description FROM subscription_plans ORDER BY price")
        plans = cursor.fetchall()
        for plan in plans:
            print(f"   {plan[0]}. {plan[1]} ({plan[2]}): ${plan[3]}/month")
            print(f"      {plan[4]}")
        
        print("\n📄 USER SUBSCRIPTIONS:")
        cursor.execute("""
            SELECT u.email, p.name, us.status, us.start_date 
            FROM user_subscriptions us
            JOIN users u ON us.user_id = u.id
            JOIN subscription_plans p ON us.plan_id = p.id
        """)
        subscriptions = cursor.fetchall()
        for sub in subscriptions:
            print(f"   {sub[0]} → {sub[1]} ({sub[2]}) since {sub[3]}")
        
        print("\n🔑 API KEYS:")
        cursor.execute("SELECT COUNT(*) FROM api_keys")
        key_count = cursor.fetchone()[0]
        print(f"   Total API Keys: {key_count}")
        
        if key_count > 0:
            cursor.execute("""
                SELECT u.email, ak.name, ak.tier_limit, ak.created_at 
                FROM api_keys ak
                JOIN users u ON ak.user_id = u.id
            """)
            api_keys = cursor.fetchall()
            for key in api_keys:
                print(f"   {key[0]} → {key[1]} ({key[2]}) created {key[3]}")
        
        print("\n💳 PAYMENTS:")
        cursor.execute("SELECT COUNT(*) FROM payments")
        total_payments = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*), SUM(amount) FROM payments WHERE status = 'succeeded'")
        successful = cursor.fetchone()
        
        print(f"   Total Payments: {total_payments}")
        print(f"   Successful: {successful[0]}")
        print(f"   Total Revenue: ${successful[1] or 0:.2f}")
        
        if successful[0] > 0:
            cursor.execute("""
                SELECT u.email, p.amount, p.status, p.created_at 
                FROM payments p
                JOIN users u ON p.user_id = u.id
                ORDER BY p.created_at DESC
                LIMIT 5
            """)
            recent_payments = cursor.fetchall()
            print("\n   Recent Payments:")
            for payment in recent_payments:
                status_icon = "✅" if payment[2] == "succeeded" else "⏳" if payment[2] == "pending" else "❌"
                print(f"   {status_icon} {payment[0]} - ${payment[1]} ({payment[2]}) on {payment[3]}")
        
        print("\n📊 USAGE STATISTICS:")
        cursor.execute("SELECT COUNT(*) FROM api_usage")
        total_usage = cursor.fetchone()[0]
        print(f"   Total API Calls: {total_usage}")
        
        if total_usage > 0:
            cursor.execute("""
                SELECT endpoint, COUNT(*) as calls 
                FROM api_usage 
                GROUP BY endpoint 
                ORDER BY calls DESC
                LIMIT 5
            """)
            top_endpoints = cursor.fetchall()
            print("\n   Top API Endpoints:")
            for endpoint in top_endpoints:
                print(f"   {endpoint[0]}: {endpoint[1]} calls")
        
        conn.close()
        
        print("\n" + "=" * 50)
        print("✅ Database view complete!")
        
    except Exception as e:
        print(f"❌ Error viewing database: {e}")

def export_database():
    """Export database to JSON file"""
    try:
        conn = sqlite3.connect('data/trading.db')
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        cursor = conn.cursor()
        
        export_data = {
            "export_date": datetime.now().isoformat(),
            "tables": {}
        }
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        for table in tables:
            cursor.execute(f"SELECT * FROM {table}")
            rows = cursor.fetchall()
            export_data["tables"][table] = [dict(row) for row in rows]
        
        # Save to file
        with open('database_export.json', 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        conn.close()
        print(f"✅ Database exported to database_export.json")
        
    except Exception as e:
        print(f"❌ Error exporting database: {e}")

if __name__ == "__main__":
    print("Choose an option:")
    print("1. View Database")
    print("2. Export Database to JSON")
    
    choice = input("Enter choice (1 or 2): ").strip()
    
    if choice == "1":
        view_database()
    elif choice == "2":
        export_database()
    else:
        print("Invalid choice. Running view_database() by default.")
        view_database()
