# logging_config.py
import logging
import logging.config
import json
import os
from datetime import datetime

def setup_logging():
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, f"app_{datetime.utcnow().strftime('%Y%m%d')}.log")
    
    # Try to use jsonlogger, fallback to simple formatter if not available
    try:
        import pythonjsonlogger
        json_formatter_class = 'pythonjsonlogger.jsonlogger.JsonFormatter'
    except ImportError:
        json_formatter_class = 'logging.Formatter'
        print("Warning: pythonjsonlogger not available, using simple formatter")
    
    LOGGING_CONFIG = {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'json': {
                'class': json_formatter_class,
                'format': '%(asctime)s %(levelname)s %(name)s %(message)s'
            },
            'simple': {
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            }
        },
        'handlers': {
            'console': {
                'class': 'logging.StreamHandler',
                'level': 'INFO',
                'formatter': 'simple',
                'stream': 'ext://sys.stdout'
            },
            'file': {
                'class': 'logging.handlers.RotatingFileHandler',
                'level': 'DEBUG',
                'formatter': 'json',
                'filename': log_file,
                'maxBytes': 10485760,  # 10MB
                'backupCount': 5,
                'encoding': 'utf8'
            }
        },
        'loggers': {
            '': {  # root logger
                'level': 'DEBUG',
                'handlers': ['console', 'file'],
                'propagate': False
            },
            'trading_system': {
                'level': 'DEBUG',
                'handlers': ['console', 'file'],
                'propagate': False
            },
            'sqlalchemy.engine': {
                'level': 'WARNING',
                'handlers': ['console', 'file'],
                'propagate': False
            }
        }
    }
    
    try:
        logging.config.dictConfig(LOGGING_CONFIG)
        logger = logging.getLogger(__name__)
        logger.info("Logging is configured")
        return logger
    except Exception as e:
        # Fallback to basic configuration
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler(log_file)
            ]
        )
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to configure logging with dictConfig: {e}")
        logger.info("Logging configured with basicConfig")
        return logger