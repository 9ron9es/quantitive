# database_viewer.py - Web-based database viewer
from flask import Flask, render_template, jsonify
import sqlite3
import json
from datetime import datetime

app = Flask(__name__)

def get_database_info():
    """Get comprehensive database information"""
    try:
        conn = sqlite3.connect('data/trading.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        info = {
            'timestamp': datetime.now().isoformat(),
            'tables': {},
            'stats': {}
        }
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence'")
        tables = [row[0] for row in cursor.fetchall()]
        
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            
            cursor.execute(f"PRAGMA table_info({table})")
            columns = [dict(row) for row in cursor.fetchall()]
            
            info['tables'][table] = {
                'count': count,
                'columns': columns
            }
        
        # Get specific stats
        cursor.execute("SELECT COUNT(*) FROM users")
        info['stats']['total_users'] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM user_subscriptions WHERE status = 'active'")
        info['stats']['active_subscriptions'] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM api_keys")
        info['stats']['total_api_keys'] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*), SUM(amount) FROM payments WHERE status = 'succeeded'")
        payments = cursor.fetchone()
        info['stats']['successful_payments'] = payments[0]
        info['stats']['total_revenue'] = payments[1] or 0
        
        conn.close()
        return info
        
    except Exception as e:
        return {'error': str(e)}

def get_table_data(table_name, limit=50):
    """Get data from specific table"""
    try:
        conn = sqlite3.connect('data/trading.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute(f"SELECT * FROM {table_name} LIMIT {limit}")
        rows = cursor.fetchall()
        
        data = [dict(row) for row in rows]
        
        # Get column info
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            'table': table_name,
            'columns': columns,
            'data': data,
            'count': len(data)
        }
        
    except Exception as e:
        return {'error': str(e)}

@app.route('/database-viewer')
def database_viewer():
    """Main database viewer page"""
    return render_template('database_viewer.html')

@app.route('/api/database-info')
def api_database_info():
    """API endpoint for database info"""
    return jsonify(get_database_info())

@app.route('/api/table/<table_name>')
def api_table_data(table_name):
    """API endpoint for table data"""
    return jsonify(get_table_data(table_name))

if __name__ == '__main__':
    app.run(debug=True, port=5001)
