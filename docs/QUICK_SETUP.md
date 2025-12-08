# Quick Setup Guide - New PC

## Step 1: Install Python
Make sure you have Python 3.10+ installed:
```bash
python --version
# or
python3 --version
```

## Step 2: Navigate to Project Directory
```bash
cd path/to/quantitive-main
```

## Step 3: Create Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

## Step 4: Install Dependencies
```bash
pip install -r requirements.txt
```

## Step 5: Create Data Directory
```bash
# Windows
mkdir data
mkdir logs

# Linux/Mac
mkdir -p data logs
```

## Step 6: Initialize Database
Run ONE of these (choose based on what you need):

### Option A: Simple Commercial Setup (Recommended for quick start)
```bash
python simple_commercial_setup.py
```
**This creates:**
- Admin: `admin@quantitive.com` / `admin123`
- Demo: `demo@quantitive.com` / `demo123`

### Option B: Full Database Setup
```bash
python init_commercial_db.py
```

### Option C: Basic Setup
```bash
python init_database.py
```

## Step 7: Fix Admin Login (IMPORTANT!)
```bash
python fix_admin_login.py
```
This ensures admin user exists and password works.

## Step 8: Create .env File (Optional but Recommended)
Create a `.env` file in the project root:
```env
SECRET_KEY=your-secret-key-here-change-this
JWT_SECRET_KEY=your-jwt-secret-key-here
FLASK_ENV=development
FLASK_DEBUG=True
```

## Step 9: Run the Application
```bash
# Option 1: Run everything (web + trading + data)
python run.py all

# Option 2: Just web server
python run.py web

# Option 3: Direct Flask run
python app.py
```

## Step 10: Access the Application
- Web Dashboard: http://localhost:5000
- Login with: `admin@quantitive.com` / `admin123`

---

## Troubleshooting

### "Module not found" errors?
```bash
# Make sure virtual environment is activated
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

### "Database not found" error?
```bash
# Run database initialization
python simple_commercial_setup.py
```

### "Can't login" error?
```bash
# Fix admin user
python fix_admin_login.py
```

### Port 5000 already in use?
```bash
# Change port in app.py or run.py
# Or kill the process using port 5000
```

### Missing CSV files?
The app will work without them, but you need market data. Either:
1. Let the data collectors run (they'll create CSV files)
2. Or populate the database with market data

---

## Quick Commands Cheat Sheet

```bash
# Activate venv
venv\Scripts\activate          # Windows
source venv/bin/activate        # Linux/Mac

# Install deps
pip install -r requirements.txt

# Setup database
python simple_commercial_setup.py
python fix_admin_login.py

# Run app
python run.py all

# Check if it's working
curl http://localhost:5000/api/v1/signals
```

---

## What Each File Does

- `simple_commercial_setup.py` - Quick database setup with admin/demo users
- `fix_admin_login.py` - Fixes admin login issues
- `run.py` - Main entry point to run the app
- `app.py` - Flask web application
- `main_scout.py` - Trading engine

---

**That's it! You should be good to go! 🚀**

