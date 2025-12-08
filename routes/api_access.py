# routes/api_access.py
from flask import Blueprint, jsonify, request
from flask_security import auth_required, current_user
from models.user import User
from models.subscription import UserSubscription, SubscriptionTier
from models.base import db
from datetime import datetime, timedelta
import secrets
import logging

logger = logging.getLogger(__name__)

api_access_bp = Blueprint('api_access', __name__)

class APIKeyManager:
    """Manages API keys for users"""
    
    @staticmethod
    def generate_api_key():
        """Generate a secure API key"""
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def create_api_key(user_id, tier_limit=None):
        """Create new API key for user"""
        api_key = APIKeyManager.generate_api_key()
        
        # Store API key in database (you'll need to create this model)
        new_key = APIKey(
            user_id=user_id,
            key_hash=secrets.sha256(api_key.encode()).hexdigest(),
            tier_limit=tier_limit,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=365)  # 1 year expiry
        )
        
        db.session.add(new_key)
        db.session.commit()
        
        return api_key, new_key

@api_access_bp.route('/keys', methods=['GET'])
@auth_required()
def get_api_keys():
    """Get user's API keys"""
    user_keys = APIKey.query.filter_by(user_id=current_user.id).all()
    
    return jsonify([{
        'id': key.id,
        'name': key.name,
        'created_at': key.created_at.isoformat(),
        'expires_at': key.expires_at.isoformat(),
        'last_used': key.last_used.isoformat() if key.last_used else None,
        'usage_count': key.usage_count,
        'status': 'active' if key.expires_at > datetime.utcnow() else 'expired'
    } for key in user_keys])

@api_access_bp.route('/keys', methods=['POST'])
@auth_required()
def create_api_key():
    """Create new API key"""
    data = request.get_json()
    name = data.get('name', 'Default Key')
    
    # Check user's subscription tier
    user_sub = UserSubscription.query.filter_by(
        user_id=current_user.id,
        status='active'
    ).first()
    
    if not user_sub:
        return jsonify({'error': 'No active subscription found'}), 403
    
    # Check API key limits based on subscription
    existing_keys = APIKey.query.filter_by(user_id=current_user.id).count()
    tier_limits = {
        SubscriptionTier.FREE: 1,
        SubscriptionTier.BASIC: 3,
        SubscriptionTier.PREMIUM: 10,
        SubscriptionTier.ENTERPRISE: -1  # Unlimited
    }
    
    max_keys = tier_limits.get(user_sub.plan.tier, 1)
    if max_keys != -1 and existing_keys >= max_keys:
        return jsonify({'error': f'API key limit reached for {user_sub.plan.tier} tier'}), 429
    
    try:
        api_key, key_obj = APIKeyManager.create_api_key(current_user.id, user_sub.plan.tier)
        
        return jsonify({
            'api_key': api_key,  # Only show once
            'key_info': {
                'id': key_obj.id,
                'name': name,
                'created_at': key_obj.created_at.isoformat(),
                'expires_at': key_obj.expires_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        logger.error(f"Failed to create API key: {e}")
        return jsonify({'error': 'Failed to create API key'}), 500

@api_access_bp.route('/keys/<int:key_id>', methods=['DELETE'])
@auth_required()
def revoke_api_key(key_id):
    """Revoke API key"""
    key = APIKey.query.filter_by(id=key_id, user_id=current_user.id).first()
    
    if not key:
        return jsonify({'error': 'API key not found'}), 404
    
    db.session.delete(key)
    db.session.commit()
    
    return jsonify({'message': 'API key revoked successfully'})

@api_access_bp.route('/usage', methods=['GET'])
@auth_required()
def get_api_usage():
    """Get API usage statistics"""
    user_keys = APIKey.query.filter_by(user_id=current_user.id).all()
    
    total_requests = sum(key.usage_count for key in user_keys)
    
    # Get user's subscription limits
    user_sub = UserSubscription.query.filter_by(
        user_id=current_user.id,
        status='active'
    ).first()
    
    tier_limits = {
        SubscriptionTier.FREE: 1000,      # 1000 requests/month
        SubscriptionTier.BASIC: 10000,    # 10K requests/month
        SubscriptionTier.PREMIUM: 100000, # 100K requests/month
        SubscriptionTier.ENTERPRISE: -1   # Unlimited
    }
    
    monthly_limit = tier_limits.get(user_sub.plan.tier if user_sub else 'free', 1000)
    
    return jsonify({
        'total_requests': total_requests,
        'monthly_limit': monthly_limit,
        'reset_date': (datetime.utcnow().replace(day=1) + timedelta(days=32)).replace(day=1).isoformat(),
        'keys': [{
            'id': key.id,
            'name': key.name,
            'usage_count': key.usage_count,
            'last_used': key.last_used.isoformat() if key.last_used else None
        } for key in user_keys]
    })

# API Key usage middleware
def track_api_usage(f):
    """Decorator to track API usage"""
    from functools import wraps
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Get API key from header
        api_key = request.headers.get('X-API-Key')
        if not api_key:
            return jsonify({'error': 'API key required'}), 401
        
        # Verify API key
        key_hash = secrets.sha256(api_key.encode()).hexdigest()
        key_obj = APIKey.query.filter_by(key_hash=key_hash).first()
        
        if not key_obj or key_obj.expires_at < datetime.utcnow():
            return jsonify({'error': 'Invalid or expired API key'}), 401
        
        # Update usage
        key_obj.usage_count += 1
        key_obj.last_used = datetime.utcnow()
        db.session.commit()
        
        # Check rate limits
        user_sub = UserSubscription.query.filter_by(
            user_id=key_obj.user_id,
            status='active'
        ).first()
        
        if user_sub:
            tier_limits = {
                SubscriptionTier.FREE: 1000,
                SubscriptionTier.BASIC: 10000,
                SubscriptionTier.PREMIUM: 100000,
                SubscriptionTier.ENTERPRISE: -1
            }
            
            monthly_limit = tier_limits.get(user_sub.plan.tier, 1000)
            if monthly_limit != -1:
                # Calculate monthly usage (simplified)
                current_month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0)
                monthly_usage = APIUsage.query.filter(
                    APIKey.id == key_obj.id,
                    APIUsage.created_at >= current_month_start
                ).count()
                
                if monthly_usage >= monthly_limit:
                    return jsonify({'error': 'API rate limit exceeded'}), 429
        
        # Add user info to request context
        request.current_user = User.query.get(key_obj.user_id)
        request.api_key = key_obj
        
        return f(*args, **kwargs)
    
    return decorated_function
