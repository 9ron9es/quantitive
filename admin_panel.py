# admin_panel.py
from flask import Blueprint, jsonify, request, render_template
from flask_security import auth_required, roles_required
from models.user import User
from models.subscription import UserSubscription, SubscriptionPlan, Payment
from models.api import APIKey, APIUsage
from models.base import db
from datetime import datetime, timedelta
import pandas as pd

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/dashboard')
@auth_required()
@roles_required('admin')
def admin_dashboard():
    """Admin dashboard with system overview"""
    
    # Get key metrics
    total_users = User.query.count()
    active_users = User.query.filter_by(active=True).count()
    total_subscriptions = UserSubscription.query.filter_by(status='active').count()
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter_by(status='succeeded').scalar() or 0
    
    # Recent activity
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_payments = Payment.query.order_by(Payment.created_at.desc()).limit(5).all()
    
    # Subscription breakdown
    subs_by_tier = db.session.query(
        SubscriptionPlan.tier,
        db.func.count(UserSubscription.id)
    ).join(UserSubscription).filter_by(status='active').group_by(SubscriptionPlan.tier).all()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         active_users=active_users,
                         total_subscriptions=total_subscriptions,
                         total_revenue=total_revenue,
                         recent_users=recent_users,
                         recent_payments=recent_payments,
                         subs_by_tier=subs_by_tier)

@admin_bp.route('/users')
@auth_required()
@roles_required('admin')
def manage_users():
    """User management interface"""
    
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = User.query
    if search:
        query = query.filter(
            db.or_(
                User.email.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%')
            )
        )
    
    users = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/users.html', users=users, search=search)

@admin_bp.route('/subscriptions')
@auth_required()
@roles_required('admin')
def manage_subscriptions():
    """Subscription management interface"""
    
    subscriptions = db.session.query(
        UserSubscription,
        User,
        SubscriptionPlan
    ).join(User).join(SubscriptionPlan).order_by(UserSubscription.created_at.desc()).all()
    
    return render_template('admin/subscriptions.html', subscriptions=subscriptions)

@admin_bp.route('/api-keys')
@auth_required()
@roles_required('admin')
def manage_api_keys():
    """API key management interface"""
    
    api_keys = db.session.query(
        APIKey,
        User
    ).join(User).order_by(APIKey.created_at.desc()).all()
    
    return render_template('admin/api_keys.html', api_keys=api_keys)

@admin_bp.route('/analytics')
@auth_required()
@roles_required('admin')
def analytics():
    """Analytics and reporting"""
    
    # Revenue over time (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    revenue_data = db.session.query(
        db.func.date(Payment.created_at).label('date'),
        db.func.sum(Payment.amount).label('revenue')
    ).filter(
        Payment.created_at >= thirty_days_ago,
        Payment.status == 'succeeded'
    ).group_by(db.func.date(Payment.created_at)).all()
    
    # User growth
    user_growth = db.session.query(
        db.func.date(User.created_at).label('date'),
        db.func.count(User.id).label('users')
    ).filter(
        User.created_at >= thirty_days_ago
    ).group_by(db.func.date(User.created_at)).all()
    
    # API usage stats
    api_usage = db.session.query(
        APIKey.name,
        db.func.count(APIUsage.id).label('requests'),
        db.func.count(db.func.distinct(APIUsage.api_key_id)).label('unique_keys')
    ).join(APIUsage).group_by(APIKey.id).order_by(db.func.count(APIUsage.id).desc()).limit(10).all()
    
    return render_template('admin/analytics.html',
                         revenue_data=revenue_data,
                         user_growth=user_growth,
                         api_usage=api_usage)

# API endpoints for admin actions
@admin_bp.route('/api/users/<int:user_id>/toggle', methods=['POST'])
@auth_required()
@roles_required('admin')
def toggle_user(user_id):
    """Toggle user active status"""
    user = User.query.get_or_404(user_id)
    user.active = not user.active
    db.session.commit()
    
    return jsonify({
        'success': True,
        'active': user.active
    })

@admin_bp.route('/api/subscriptions/<int:sub_id>/cancel', methods=['POST'])
@auth_required()
@roles_required('admin')
def cancel_subscription(sub_id):
    """Cancel user subscription"""
    subscription = UserSubscription.query.get_or_404(sub_id)
    subscription.status = 'cancelled'
    subscription.end_date = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Subscription cancelled'
    })

@admin_bp.route('/api/reports/export')
@auth_required()
@roles_required('admin')
def export_report():
    """Export various reports"""
    report_type = request.args.get('type', 'users')
    
    if report_type == 'users':
        users = User.query.all()
        data = [{
            'ID': user.id,
            'Email': user.email,
            'Username': user.username,
            'Active': user.active,
            'Created': user.created_at.isoformat(),
            'Last Login': user.last_login_at.isoformat() if user.last_login_at else 'Never'
        } for user in users]
        
    elif report_type == 'revenue':
        payments = Payment.query.filter_by(status='succeeded').all()
        data = [{
            'Payment ID': payment.id,
            'User ID': payment.user_id,
            'Amount': float(payment.amount),
            'Currency': payment.currency,
            'Method': payment.payment_method,
            'Date': payment.created_at.isoformat()
        } for payment in payments]
        
    elif report_type == 'api_usage':
        usage = db.session.query(APIUsage, APIKey, User).join(APIKey).join(User).all()
        data = [{
            'User': user.email,
            'API Key': api_key.name,
            'Endpoint': usage.endpoint,
            'Method': usage.method,
            'Status': usage.status_code,
            'Response Time (ms)': usage.response_time_ms,
            'Date': usage.created_at.isoformat()
        } for usage, api_key, user in usage]
    
    # Convert to CSV (you'd use a proper CSV library in production)
    df = pd.DataFrame(data)
    csv_data = df.to_csv(index=False)
    
    return jsonify({
        'success': True,
        'data': csv_data,
        'filename': f'{report_type}_report_{datetime.utcnow().strftime("%Y%m%d")}.csv'
    })
