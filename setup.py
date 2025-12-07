import os
from pathlib import Path
from application import create_app, db
from models import create_default_plans

def init_db():
    # Create data directory if it doesn't exist
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    # Create logs directory if it doesn't exist
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # Initialize the app and database
    app = create_app()
    
    with app.app_context():
        # Create all database tables
        db.create_all()
        print("✅ Database tables created successfully!")
        
        # Create default subscription plans
        create_default_plans()
        print("✅ Default subscription plans created!")
        
        # Create initial admin user
        from models.user import User, Role, user_datastore
        if not User.query.filter_by(email='admin@example.com').first():
            admin_role = Role(name='admin', description='Administrator')
            db.session.add(admin_role)
            db.session.commit()
            
            admin_user = user_datastore.create_user(
                username='admin',
                email='admin@example.com',
                password='admin123',
                roles=[admin_role]
            )
            db.session.commit()
            print("✅ Admin user created successfully!")
            print("   Email: admin@example.com")
            print("   Password: admin123")
            print("\n❗ Please change the default admin password after first login!")

if __name__ == "__main__":
    init_db()
