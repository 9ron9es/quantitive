# application.py
from flask import Flask
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from models.base import db, bcrypt, login_manager, limiter, cors, security
from config import current_config
from datetime import timedelta
import logging
from logging.handlers import RotatingFileHandler
import os

def create_app(config=None):
    # Create and configure the app
    app = Flask(__name__)
    
    # Load configuration
    app.config.from_object(config or current_config)
    
    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    jwt = JWTManager(app)
    limiter.init_app(app)
    cors.init_app(app)
    
    # Initialize security with user datastore
    from models.user import User, Role
    from flask_security import SQLAlchemyUserDatastore
    user_datastore = SQLAlchemyUserDatastore(db, User, Role)
    security.init_app(app, user_datastore)
    
    # Configure JWT
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)
    app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(days=30)
    
    # Set up logging
    if not os.path.exists('logs'):
        os.mkdir('logs')
    file_handler = RotatingFileHandler('logs/trading.log', maxBytes=10240, backupCount=10)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('Trading platform startup')
    
    # Register blueprints
    try:
        from routes.auth import auth_bp
        from routes.trading import trading_bp
        from routes.subscription import subscription_bp
        from routes.api_access import api_access_bp
        from routes.trading_api import trading_api_bp
        
        app.register_blueprint(auth_bp, url_prefix='/api/auth')
        app.register_blueprint(trading_bp, url_prefix='/api/trading')
        app.register_blueprint(subscription_bp, url_prefix='/api/subscription')
        app.register_blueprint(api_access_bp, url_prefix='/api/access')
        app.register_blueprint(trading_api_bp, url_prefix='/api/v1')
        
    except ImportError as e:
        print(f"Warning: Could not import some blueprints: {e}")
    
    return app

# Create app instance
app = create_app()

if __name__ == '__main__':
    app.run(debug=True)