# models/__init__.py
from flask import Flask
from flask_cors import CORS
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_jwt_extended import JWTManager
from flask_security import SQLAlchemyUserDatastore

from config import current_config
from models.base import db
from models.user import User, Role

# Initialize extensions
migrate = Migrate()
jwt = JWTManager()
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[current_config.RATELIMIT_DEFAULT],
    storage_uri=current_config.RATELIMIT_STORAGE_URL
)
cors = CORS()

# Setup Flask-Security
user_datastore = SQLAlchemyUserDatastore(db, User, Role)

def create_app(config_object=None):
    """Create and configure the Flask application."""
    
    # Create and configure the app
    app = Flask(__name__)
    
    # Load configuration
    app.config.from_object(config_object or current_config)
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)
    cors.init_app(app)
    
    # Register blueprints
    register_blueprints(app)
    
    # Initialize database (manual creation to avoid path issues)
    # with app.app_context():
    #     db.create_all()
    
    return app

def register_blueprints(app):
    """Register Flask blueprints."""
    try:
        from routes.auth import auth_bp
        from routes.trading import trading_bp
        from routes.subscription import subscription_bp
        from routes.api_access import api_access_bp
        from routes.trading_api import trading_api_bp
        
        # API Routes
        app.register_blueprint(auth_bp, url_prefix='/api/auth')
        app.register_blueprint(trading_bp, url_prefix='/api/trading')
        app.register_blueprint(subscription_bp, url_prefix='/api/subscription')
        app.register_blueprint(api_access_bp, url_prefix='/api/access')
        app.register_blueprint(trading_api_bp, url_prefix='/api/v1')
        
    except ImportError as e:
        print(f"Warning: Could not import some blueprints: {e}")
    
    # Health check endpoint
    @app.route('/health')
    def health_check():
        return {'status': 'healthy'}, 200