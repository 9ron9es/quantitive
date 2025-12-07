from datetime import datetime, timedelta
from models.subscription import SubscriptionPlan, UserSubscription, Payment
from models.user import User
from models.base import db
import stripe
import logging

logger = logging.getLogger(__name__)

class PaymentProcessor:
    """Handles payment processing for the application"""
    
    def __init__(self, app=None):
        if app is not None:
            self.init_app(app)
    
    def init_app(self, app):
        """Initialize payment processor with Flask app"""
        self.stripe_secret_key = app.config.get('STRIPE_SECRET_KEY')
        self.stripe_public_key = app.config.get('STRIPE_PUBLIC_KEY')
        self.webhook_secret = app.config.get('STRIPE_WEBHOOK_SECRET')
        
        # Initialize Stripe
        if self.stripe_secret_key:
            stripe.api_key = self.stripe_secret_key
    
    def create_customer(self, user, payment_method=None):
        """Create a Stripe customer for the user"""
        if not user.email:
            raise ValueError("User must have an email address")
            
        customer = stripe.Customer.create(
            email=user.email,
            name=user.username,
            payment_method=payment_method,
            invoice_settings={
                'default_payment_method': payment_method
            } if payment_method else None
        )
        return customer
    
    def create_subscription(self, user, plan_id, payment_method=None):
        """Create a subscription for the user"""
        # Get the plan from the database
        plan = SubscriptionPlan.query.get(plan_id)
        if not plan:
            raise ValueError("Invalid subscription plan")
        
        # Create or update the customer
        customer = self.create_customer(user, payment_method)
        
        # Create the subscription in Stripe
        subscription = stripe.Subscription.create(
            customer=customer.id,
            items=[{
                'price': plan.stripe_price_id,  # Assuming you have this field
            }],
            expand=['latest_invoice.payment_intent'],
        )
        
        # Create or update the user's subscription in the database
        user_subscription = UserSubscription(
            user_id=user.id,
            plan_id=plan.id,
            status='active',
            current_period_start=datetime.utcfromtimestamp(subscription.current_period_start),
            current_period_end=datetime.utcfromtimestamp(subscription.current_period_end),
            payment_method='stripe',
            payment_id=subscription.id
        )
        
        db.session.add(user_subscription)
        db.session.commit()
        
        return user_subscription
    
    def handle_webhook(self, payload, sig_header):
        """Handle Stripe webhook events"""
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, self.webhook_secret
            )
        except ValueError as e:
            logger.error(f"Invalid payload: {e}")
            return {'error': 'Invalid payload'}, 400
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid signature: {e}")
            return {'error': 'Invalid signature'}, 400
        
        # Handle the event
        if event['type'] == 'payment_intent.succeeded':
            payment_intent = event['data']['object']
            self.handle_payment_succeeded(payment_intent)
        elif event['type'] == 'payment_intent.payment_failed':
            payment_intent = event['data']['object']
            self.handle_payment_failed(payment_intent)
        
        return {'status': 'success'}, 200
    
    def handle_payment_succeeded(self, payment_intent):
        """Handle successful payment"""
        # Log the successful payment
        payment = Payment(
            payment_id=payment_intent.id,
            amount=payment_intent.amount / 100,  # Convert from cents
            currency=payment_intent.currency,
            status=payment_intent.status,
            payment_method=payment_intent.payment_method_types[0] if payment_intent.payment_method_types else 'card',
            metadata={
                'customer': payment_intent.customer,
                'invoice': payment_intent.invoice,
            }
        )
        
        db.session.add(payment)
        db.session.commit()
    
    def handle_payment_failed(self, payment_intent):
        """Handle failed payment"""
        # Log the failed payment
        payment = Payment(
            payment_id=payment_intent.id,
            amount=payment_intent.amount / 100,  # Convert from cents
            currency=payment_intent.currency,
            status='failed',
            payment_method=payment_intent.payment_method_types[0] if payment_intent.payment_method_types else 'card',
            metadata={
                'customer': payment_intent.customer,
                'invoice': payment_intent.invoice,
                'failure_message': payment_intent.last_payment_error.message if hasattr(payment_intent, 'last_payment_error') else None
            }
        )
        
        db.session.add(payment)
        db.session.commit()
        
        # Optionally, update the user's subscription status
        subscription = UserSubscription.query.filter_by(payment_id=payment_intent.invoice).first()
        if subscription:
            subscription.status = 'past_due'
            db.session.commit()

# Create a global instance of the payment processor
payment_processor = PaymentProcessor()
