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
    from app import app
    logger.info("Starting web server...")
    app.run(host='0.0.0.0', port=5000, debug=False)

def start_trading_engine():
    """Start the main trading engine."""
    from main_scout import enhanced_main_loop_with_scout
    logger.info("Starting trading engine...")
    enhanced_main_loop_with_scout()

def start_data_worker():
    """Start the data collection worker."""
    from data_aggregator import run_data_collector
    logger.info("Starting data worker...")
    run_data_collector()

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
    subparsers.add_parser('all', help='Start all services')
    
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
