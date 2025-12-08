
import logging, os
from logging.handlers import RotatingFileHandler

def get_logger(name='trading_system'):
    log_path = os.path.join(os.path.dirname(__file__), 'logs')
    os.makedirs(log_path, exist_ok=True)
    file = os.path.join(log_path, 'trading_system.log')
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(file, maxBytes=5*1024*1024, backupCount=5)
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s')
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    # also log to stdout for convenience
    import sys
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    return logger
