from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_security import SQLAlchemyUserDatastore, Security
from flask_cors import CORS

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()
bcrypt = Bcrypt()
jwt = JWTManager()
login_manager = LoginManager()
limiter = Limiter(key_func=get_remote_address)
cors = CORS()

# Setup Flask-Security
from models.user import User, Role
user_datastore = SQLAlchemyUserDatastore(db, User, Role)
security = Security()

def init_app(app):
    """Initialize Flask extensions"""
    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)
    jwt.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    cors.init_app(app)
    security.init_app(app, user_datastore)