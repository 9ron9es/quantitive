from models.base import db
from models.user import User, Role
from models.subscription import SubscriptionPlan, UserSubscription, Payment, create_default_plans
from application import create_app
import os

def init_db():
    app = create_app()
    
    with app.app_context():
        # Create all database tables
        print("Creating database tables...")
        db.create_all()
        
        # Create default roles
        print("Creating default roles...")
        admin_role = Role.query.filter_by(name='admin').first()
        if not admin_role:
            admin_role = Role(name='admin', description='Administrator')
            db.session.add(admin_role)
            
        user_role = Role.query.filter_by(name='user').first()
        if not user_role:
            user_role = Role(name='user', description='Regular user')
            db.session.add(user_role)
        
        # Create admin user if it doesn't exist
        admin_email = os.getenv('ADMIN_EMAIL', 'admin@example.com')
        admin_password = os.getenv('ADMIN_PASSWORD', 'ChangeMe123!')
        
        admin_user = User.query.filter_by(email=admin_email).first()
        if not admin_user:
            from models.base import user_datastore
            admin_user = user_datastore.create_user(
                email=admin_email,
                password=admin_password,
                username='admin',
                active=True
            )
            admin_user.roles.append(admin_role)
            db.session.commit()
            print(f"Created admin user with email: {admin_email}")
        
        # Create default subscription plans
        print("Creating default subscription plans...")
        create_default_plans()
        
        print("Database initialization complete!")

if __name__ == '__main__':
    init_db()
