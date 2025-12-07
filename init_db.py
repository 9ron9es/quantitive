# init_db.py
from models.base import db
from models.user import User, Role
from models.subscription import SubscriptionPlan, UserSubscription, Payment
from application import create_app
import os
from datetime import datetime, timedelta

def create_default_plans():
    """Create default subscription plans if they don't exist"""
    plans = [
        {
            'name': 'Free Tier',
            'tier': 'free',
            'price': 0,
            'interval': 'month',
            'description': 'Basic access with limited features',
            'features': ['Basic analytics', 'Limited API access', 'Community support']
        },
        {
            'name': 'Basic Plan',
            'tier': 'basic',
            'price': 29.99,
            'interval': 'month',
            'description': 'For individual traders',
            'features': ['Advanced analytics', 'Full API access', 'Priority support']
        },
        {
            'name': 'Premium Plan',
            'tier': 'premium',
            'price': 99.99,
            'interval': 'month',
            'description': 'For active traders',
            'features': ['Premium analytics', 'Webhook support', '24/7 support']
        }
    ]
    
    for plan_data in plans:
        plan = SubscriptionPlan.query.filter_by(tier=plan_data['tier']).first()
        if not plan:
            plan = SubscriptionPlan(**plan_data)
            db.session.add(plan)
    
    db.session.commit()

def init_db():
    app = create_app()
    
    with app.app_context():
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
            db.session.commit()
        
        # Create admin user if it doesn't exist
        admin_email = os.getenv('ADMIN_EMAIL', 'admin@example.com')
        admin_password = os.getenv('ADMIN_PASSWORD', 'ChangeMe123!')
        
        from models.base import user_datastore
        admin_user = user_datastore.find_user(email=admin_email)
        if not admin_user:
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