# init_commercial_db.py - Initialize commercial database features
from models.base import db, bcrypt
from models.user import User, Role
from models.subscription import SubscriptionPlan, UserSubscription
from models.api import APIKey
from models import create_app
import os

def init_commercial_database():
    """Initialize the commercial database features"""
    
    app = create_app()
    
    with app.app_context():
        try:
            # Create all tables
            db.create_all()
            print("✅ Database tables created")
            
            # Create default roles
            if not Role.query.filter_by(name='admin').first():
                admin_role = Role(name='admin', description='System administrator')
                user_role = Role(name='user', description='Regular user')
                premium_role = Role(name='premium', description='Premium user')
                
                db.session.add(admin_role)
                db.session.add(user_role)
                db.session.add(premium_role)
                
                db.session.commit()
                print("✅ Default roles created")
            
            # Create default subscription plans
            if not SubscriptionPlan.query.first():
                plans = [
                    SubscriptionPlan(
                        name='Free Tier',
                        tier='free',
                        price=0.00,
                        interval='month',
                        description='Perfect for getting started with our trading signals',
                        features={
                            'api_requests': 1000,
                            'signals': 'basic',
                            'backtest': 'limited',
                            'support': 'community',
                            'webhooks': 0,
                            'api_keys': 1
                        }
                    ),
                    SubscriptionPlan(
                        name='Basic Plan',
                        tier='basic',
                        price=29.99,
                        interval='month',
                        description='Great for casual traders',
                        features={
                            'api_requests': 10000,
                            'signals': 'advanced',
                            'backtest': 'unlimited',
                            'support': 'email',
                            'webhooks': 3,
                            'api_keys': 3,
                            'strategies': ['conservative', 'balanced']
                        }
                    ),
                    SubscriptionPlan(
                        name='Premium Plan',
                        tier='premium',
                        price=99.99,
                        interval='month',
                        description='Professional trading tools',
                        features={
                            'api_requests': 100000,
                            'signals': 'premium',
                            'backtest': 'advanced',
                            'support': 'priority',
                            'webhooks': 10,
                            'api_keys': 10,
                            'strategies': ['conservative', 'balanced', 'aggressive'],
                            'custom_signals': True,
                            'real_time_alerts': True
                        }
                    ),
                    SubscriptionPlan(
                        name='Enterprise',
                        tier='enterprise',
                        price=499.99,
                        interval='month',
                        description='Institutional grade platform',
                        features={
                            'api_requests': 'unlimited',
                            'signals': 'institutional',
                            'backtest': 'custom',
                            'support': 'dedicated',
                            'webhooks': 'unlimited',
                            'api_keys': 'unlimited',
                            'strategies': 'all',
                            'custom_signals': True,
                            'real_time_alerts': True,
                            'white_label': True,
                            'dedicated_infrastructure': True,
                            'custom_integrations': True
                        }
                    )
                ]
                
                for plan in plans:
                    db.session.add(plan)
                
                db.session.commit()
                print("✅ Default subscription plans created")
            
            # Create admin user
            if not User.query.filter_by(email='admin@quantitive.com').first():
                admin_user = User(
                    email='admin@quantitive.com',
                    username='admin',
                    password=bcrypt.generate_password_hash('admin123').decode('utf-8'),
                    active=True
                )
                
                # Assign admin role
                admin_role = Role.query.filter_by(name='admin').first()
                admin_user.roles.append(admin_role)
                
                db.session.add(admin_user)
                db.session.commit()
                print("✅ Admin user created (admin@quantitive.com / admin123)")
            
            # Create demo user
            if not User.query.filter_by(email='demo@quantitive.com').first():
                demo_user = User(
                    email='demo@quantitive.com',
                    username='demo',
                    password=bcrypt.generate_password_hash('demo123').decode('utf-8'),
                    active=True
                )
                
                # Assign user role
                user_role = Role.query.filter_by(name='user').first()
                demo_user.roles.append(user_role)
                
                db.session.add(demo_user)
                db.session.commit()
                
                # Give demo user a free subscription
                free_plan = SubscriptionPlan.query.filter_by(tier='free').first()
                demo_subscription = UserSubscription(
                    user_id=demo_user.id,
                    plan_id=free_plan.id,
                    status='active'
                )
                
                db.session.add(demo_subscription)
                db.session.commit()
                print("✅ Demo user created (demo@quantitive.com / demo123)")
            
            print("\n🎉 Commercial database initialization complete!")
            print("\nDefault login credentials:")
            print("Admin: admin@quantitive.com / admin123")
            print("Demo:  demo@quantitive.com / demo123")
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    init_commercial_database()
