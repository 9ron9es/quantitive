#!/bin/bash

echo "========================================"
echo "Quantitive Trading Platform - Setup"
echo "========================================"
echo ""

echo "[1/6] Creating virtual environment..."
python3 -m venv venv
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to create virtual environment"
    echo "Make sure Python 3 is installed: python3 --version"
    exit 1
fi

echo "[2/6] Activating virtual environment..."
source venv/bin/activate

echo "[3/6] Installing dependencies..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies"
    exit 1
fi

echo "[4/6] Creating data directories..."
mkdir -p data logs

echo "[5/6] Initializing database..."
python3 simple_commercial_setup.py
if [ $? -ne 0 ]; then
    echo "WARNING: Database setup had issues, but continuing..."
fi

echo "[6/6] Fixing admin login..."
python3 fix_admin_login.py

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "To run the application:"
echo "  1. Activate venv: source venv/bin/activate"
echo "  2. Run: python3 run.py all"
echo ""
echo "Default login:"
echo "  Email: admin@quantitive.com"
echo "  Password: admin123"
echo ""

