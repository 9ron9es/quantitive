# routes/subscription.py
from flask import Blueprint, jsonify, request
from flask_security import auth_required, current_user
from models.subscription import SubscriptionPlan, UserSubscription
from models.base import db

subscription_bp = Blueprint('subscription', __name__)

@subscription_bp.route('/plans', methods=['GET'])
@auth_required()
def get_plans():
    plans = SubscriptionPlan.query.all()
    return jsonify([{
        'id': plan.id,
        'name': plan.name,
        'tier': plan.tier,
        'price': float(plan.price),
        'interval': plan.interval,
        'description': plan.description,
        'features': plan.features
    } for plan in plans])

@subscription_bp.route('/subscribe', methods=['POST'])
@auth_required()
def subscribe():
    data = request.get_json()
    plan_id = data.get('plan_id')
    
    if not plan_id:
        return jsonify({'error': 'Plan ID is required'}), 400
    
    plan = SubscriptionPlan.query.get(plan_id)
    if not plan:
        return jsonify({'error': 'Invalid plan ID'}), 404
    
    # Check if user already has an active subscription
    active_sub = UserSubscription.query.filter_by(
        user_id=current_user.id,
        status='active'
    ).first()
    
    if active_sub:
        return jsonify({'error': 'User already has an active subscription'}), 400
    
    # Create new subscription
    new_sub = UserSubscription(
        user_id=current_user.id,
        plan_id=plan.id,
        status='active',
        start_date=datetime.utcnow(),
        end_date=datetime.utcnow() + timedelta(days=30),  # 1 month subscription
        payment_method='stripe'  # or your payment method
    )
    
    db.session.add(new_sub)
    db.session.commit()
    
    return jsonify({
        'message': 'Subscription created successfully',
        'subscription_id': new_sub.id
    }), 201