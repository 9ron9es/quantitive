#!/bin/bash

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Install TA-Lib (requires system dependencies)
echo "Installing TA-Lib..."
if ! command -v ta-lib-config &> /dev/null; then
    echo "TA-Lib not found. Installing system dependencies..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        # macOS
        brew install ta-lib
    elif [[ -f /etc/debian_version ]]; then
        # Debian/Ubuntu
        sudo apt-get update
        sudo apt-get install -y build-essential
        wget http://prdownloads.sourceforge.net/ta-lib/ta-lib-0.4.0-src.tar.gz
        tar -xzf ta-lib-0.4.0-src.tar.gz
        cd ta-lib/
        ./configure --prefix=/usr
        make
        sudo make install
        cd ..
        rm -rf ta-lib/ ta-lib-0.4.0-src.tar.gz
    else
        echo "Please install TA-Lib manually for your system."
        echo "See: https://github.com/mrjbq7/ta-lib#dependencies"
    fi
fi

# Install Python TA-Lib bindings
pip install TA-Lib

# Create necessary directories
echo "Creating directories..."
mkdir -p logs data/backtests data/models data/notebooks

# Initialize the database
echo "Initializing database..."
python setup.py

# Set up environment variables
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "Please update the .env file with your configuration and run 'source .env'"
fi

# Install NLTK data
echo "Downloading NLTK data..."
python -c "import nltk; nltk.download('punkt'); nltk.download('vader_lexicon'); nltk.download('stopwords')"

echo ""
echo "✅ Setup complete!"
echo "To activate the virtual environment, run:"
echo "source venv/bin/activate"
echo ""
echo "To start the development server:"
echo "flask run"
