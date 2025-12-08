#!/usr/bin/env python3
"""
Main entry point for the trading system.
Manages different components: web server, trading engine, data workers.
"""
import argparse
import logging
import sys
import signal
import time
import os
from multiprocessing import Process
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/system.log')
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
import os
os.makedirs('logs', exist_ok=True)
os.makedirs('data', exist_ok=True)

def start_web_server():
    """Start the Flask web server."""
    # Import app from app.py (the app/ directory should not conflict if __init__.py is removed)
    from app import app
    logger.info("Starting web server...")
    app.run(host='0.0.0.0', port=5000, debug=False)

def start_trading_engine():
    """Start the main trading engine."""
    # Setup GPU support
    try:
        from utils.gpu_support import setup_gpu, is_gpu_available, get_device
        setup_gpu()
        if is_gpu_available():
            logger.info(f"GPU acceleration enabled: {get_device()}")
        else:
            logger.info("Running on CPU (GPU not available or disabled)")
    except Exception as e:
        logger.warning(f"Could not setup GPU support: {e}")
    
    from main_scout import enhanced_main_loop_with_scout
    logger.info("Starting trading engine...")
    enhanced_main_loop_with_scout()

def start_data_worker():
    """Start the data collection worker."""
    # Data collector is optional - check if it exists
    try:
        # Try to import from data_aggregator
        from data_aggregator import run_data_collector
        logger.info("Starting data worker...")
        run_data_collector()
    except ImportError:
        # If run_data_collector doesn't exist, try alternative data collection
        try:
            # Try importing data collection from app.py if it exists
            logger.info("Data collector not found, skipping data worker...")
            logger.info("Data will be collected through the web interface instead.")
            # Keep process alive but do nothing
            import time
            while True:
                time.sleep(60)
        except Exception as e:
            logger.error(f"Error in data worker: {e}")
            import time
            while True:
                time.sleep(60)

def start_all():
    """Start all components in separate processes."""
    processes = []
    
    # Start web server
    web_process = Process(target=start_web_server)
    web_process.start()
    processes.append(web_process)
    
    # Start trading engine
    trade_process = Process(target=start_trading_engine)
    trade_process.start()
    processes.append(trade_process)
    
    # Start data worker
    data_process = Process(target=start_data_worker)
    data_process.start()
    processes.append(data_process)
    
    # Handle graceful shutdown
    def signal_handler(sig, frame):
        logger.info("Shutting down...")
        for p in processes:
            p.terminate()
            p.join()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Keep main process alive
    while True:
        time.sleep(1)

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Trading System')
    subparsers = parser.add_subparsers(dest='command')
    
    # Web server command
    subparsers.add_parser('web', help='Start web server')
    
    # Trading engine command
    subparsers.add_parser('trading', help='Start trading engine')
    
    # Data worker command
    subparsers.add_parser('data_worker', help='Start data worker')
    
    # Start all services
    all_parser = subparsers.add_parser('all', help='Start all services')
    all_parser.add_argument('--gpu', action='store_true', help='Enable GPU acceleration (if available)')
    all_parser.add_argument('--cpu', action='store_true', help='Force CPU mode (disable GPU)')
    
    # Database commands
    db_parser = subparsers.add_parser('db', help='Database operations')
    db_parser.add_argument('action', choices=['init', 'reset'], help='Database action')
    
    args = parser.parse_args()
    
    if args.command == 'web':
        start_web_server()
    elif args.command == 'trading':
        start_trading_engine()
    elif args.command == 'data_worker':
        start_data_worker()
    elif args.command == 'all':
        # Setup GPU before starting
        try:
            from utils.gpu_support import setup_gpu, is_gpu_available, get_device
            force_cpu = getattr(args, 'cpu', False)
            use_gpu = getattr(args, 'gpu', False)
            if use_gpu:
                os.environ['USE_GPU'] = 'true'
            elif force_cpu:
                os.environ['USE_GPU'] = 'false'
            setup_gpu(force_cpu=force_cpu)
            if is_gpu_available():
                logger.info(f"🚀 GPU acceleration enabled: {get_device()}")
            else:
                logger.info("💻 Running on CPU")
        except Exception as e:
            logger.warning(f"GPU setup warning: {e}")
        
        start_all()
    elif args.command == 'db':
        if args.action == 'init':
            from database import init_database
            init_database()
        elif args.action == 'reset':
            if input("Are you sure you want to reset the database? (y/n): ").lower() == 'y':
                import os
                if os.path.exists('data/trading.db'):
                    os.remove('data/trading.db')
                from database import init_database
                init_database()
                logger.info("Database reset successfully")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
