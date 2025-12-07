# services/payment_processor.py
import os
import stripe
from datetime import datetime, timedelta
from decimal import Decimal
from models import db, User, SubscriptionPlan, UserSubscription, Payment
from models.subscription import create_default_plans
import logging
from typing import Optional, Dict, Any, Tuple

logger = logging.getLogger(__name__)

class PaymentProcessor:
    def __init__(self):
        # Initialize Stripe
        self.stripe_secret_key = os.getenv('STRIPE_SECRET_KEY')
        self.stripe_webhook_secret = os.getenv('STRIPE_WEBHOOK_SECRET')
        self.stripe_public_key = os.getenv('STRIPE_PUBLIC_KEY')
        
        if self.stripe_secret_key:
            stripe.api_key = self.stripe_secret_key
        
        # Initialize Coinbase Commerce
        self.coinbase_api_key = os.getenv('COINBASE_API_KEY')
        self.coinbase_webhook_secret = os.getenv('COINBASE_WEBHOOK_SECRET')
        
        # Ensure default plans exist
        with db.session.no_autoflush:
            create_default_plans()
    
    # Stripe Integration
    def create_stripe_customer(self, user: User) -> Optional[str]:
        """Create a Stripe customer for the user"""
        try:
            customer = stripe.Customer.create(
                email=user.email,
                name=user.username,
                metadata={'user_id': user.id}
            )
            return customer.id
        except Exception as e:
            logger.error(f"Error creating Stripe customer: {str(e)}")
            return None
    
    def create_stripe_checkout_session(
        self, 
        user: User, 
        plan_id: int, 
        is_yearly: bool = False
    ) -> Tuple[Optional[str], Optional[str]]:
        """Create a Stripe checkout session"""
        try:
            plan = SubscriptionPlan.query.get(plan_id)
            if not plan:
                return None, "Invalid plan ID"
            
            price = plan.price_yearly if is_yearly else plan.price_monthly
            interval = 'year' if is_yearly else 'month'
            
            # Create or get Stripe price
            price_data = {
                'currency': 'usd',
                'product_data': {
                    'name': f"{plan.name} Plan ({'Yearly' if is_yearly else 'Monthly'})",
                    'description': plan.description
                },
                'recurring': {'interval': interval},
                'unit_amount': int(price * 100)  # Convert to cents
            }
            
            # Create checkout session
            session = stripe.checkout.Session.create(
                customer_email=user.email,
                payment_method_types=['card'],
                line_items=[{
                    'price_data': price_data,
                    'quantity': 1,
                }],
                mode='subscription',
                success_url=f"{os.getenv('FRONTEND_URL')}/payment/success?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{os.getenv('FRONTEND_URL')}/pricing",
                metadata={
                    'user_id': user.id,
                    'plan_id': plan.id,
                    'is_yearly': str(is_yearly)
                }
            )
            
            return session.url, None
        except Exception as e:
            logger.error(f"Error creating Stripe checkout: {str(e)}")
            return None, str(e)
    
    def handle_stripe_webhook(self, payload: bytes, sig_header: str) -> Tuple[bool, str]:
        """Handle Stripe webhook events"""
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, self.stripe_webhook_secret
            )
            
            if event['type'] == 'checkout.session.completed':
                session = event['data']['object']
                return self._handle_successful_payment(session, 'stripe')
            elif event['type'] == 'customer.subscription.updated':
                subscription = event['data']['object']
                return self._handle_subscription_update(subscription, 'stripe')
            elif event['type'] == 'customer.subscription.deleted':
                subscription = event['data']['object']
                return self._handle_subscription_cancellation(subscription, 'stripe')
            
            return True, "Webhook processed successfully"
        except ValueError as e:
            logger.error(f"Invalid Stripe webhook payload: {str(e)}")
            return False, "Invalid payload"
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid Stripe webhook signature: {str(e)}")
            return False, "Invalid signature"
        except Exception as e:
            logger.error(f"Error processing Stripe webhook: {str(e)}")
            return False, str(e)
    
    # Coinbase Commerce Integration
    def create_coinbase_checkout(
        self, 
        user: User, 
        plan_id: int, 
        is_yearly: bool = False
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Create a Coinbase Commerce checkout"""
        try:
            if not self.coinbase_client:
                return None, "Coinbase Commerce not configured"
                
            plan = SubscriptionPlan.query.get(plan_id)
            if not plan:
                return None, "Invalid plan ID"
            
            price = plan.price_yearly if is_yearly else plan.price_monthly
            interval = 'yearly' if is_yearly else 'monthly'
            
            # Create checkout
            checkout = {
                'name': f"{plan.name} Plan ({interval.capitalize()})",
                'description': plan.description,
                'pricing_type': 'fixed_price',
                'local_price': {
                    'amount': str(price),
                    'currency': 'USD'
                },
                'metadata': {
                    'user_id': user.id,
                    'plan_id': plan.id,
                    'is_yearly': str(is_yearly)
                },
                'redirect_url': f"{os.getenv('FRONTEND_URL')}/payment/success",
                'cancel_url': f"{os.getenv('FRONTEND_URL')}/pricing"
            }
            
            return checkout, None
        except Exception as e:
            logger.error(f"Error creating Coinbase checkout: {str(e)}")
            return None, str(e)
    
    def handle_coinbase_webhook(self, payload: Dict[str, Any], sig_header: str) -> Tuple[bool, str]:
        """Handle Coinbase Commerce webhook events"""
        try:
            if not self.coinbase_webhook_secret:
                return False, "Webhook secret not configured"
                
            # Verify webhook signature
            # Note: In a real implementation, you would verify the signature here
            
            event_type = payload.get('event', {}).get('type', '')
            
            if event_type == 'charge:confirmed':
                charge = payload.get('event', {}).get('data', {})
                return self._handle_successful_payment(charge, 'coinbase')
            elif event_type == 'charge:failed':
                charge = payload.get('event', {}).get('data', {})
                return self._handle_failed_payment(charge, 'coinbase')
            
            return True, "Webhook processed successfully"
        except Exception as e:
            logger.error(f"Error processing Coinbase webhook: {str(e)}")
            return False, str(e)
    
    # Helper methods
    def _handle_successful_payment(
        self, 
        payment_data: Dict[str, Any], 
        payment_method: str
    ) -> Tuple[bool, str]:
        """Handle successful payment from any payment method"""
        try:
            if payment_method == 'stripe':
                user_id = payment_data['metadata'].get('user_id')
                plan_id = payment_data['metadata'].get('plan_id')
                is_yearly = payment_data['metadata'].get('is_yearly', 'false').lower() == 'true'
                amount = payment_data.get('amount_total', 0) / 100  # Convert from cents
            elif payment_method == 'coinbase':
                user_id = payment_data.get('metadata', {}).get('user_id')
                plan_id = payment_data.get('metadata', {}).get('plan_id')
                is_yearly = payment_data.get('metadata', {}).get('is_yearly', 'false').lower() == 'true'
                amount = float(payment_data.get('pricing', {}).get('local', {}).get('amount', 0))
            else:
                return False, "Unsupported payment method"
            
            if not user_id or not plan_id:
                return False, "Missing user or plan information"
            
            # Get or create user subscription
            subscription = UserSubscription.query.filter_by(
                user_id=user_id,
                status='active'
            ).first()
            
            now = datetime.utcnow()
            if is_yearly:
                period_end = now + timedelta(days=365)
            else:
                period_end = now + timedelta(days=30)
            
            if not subscription:
                # Create new subscription
                subscription = UserSubscription(
                    user_id=user_id,
                    plan_id=plan_id,
                    status='active',
                    current_period_start=now,
                    current_period_end=period_end,
                    payment_method=payment_method,
                    payment_id=str(payment_data.get('id', ''))
                )
                db.session.add(subscription)
            else:
                # Update existing subscription
                subscription.plan_id = plan_id
                subscription.status = 'active'
                subscription.current_period_start = now
                subscription.current_period_end = period_end
                subscription.cancel_at_period_end = False
                subscription.payment_method = payment_method
                subscription.payment_id = str(payment_data.get('id', ''))
                subscription.updated_at = now
            
            # Record payment
            payment = Payment(
                user_id=user_id,
                subscription_id=subscription.id,
                amount=Decimal(str(amount)),
                currency='USD',
                payment_method=payment_method,
                payment_id=str(payment_data.get('id', '')),
                status='completed',
                description=f"Payment for {subscription.plan.name} plan"
            )
            db.session.add(payment)
            
            db.session.commit()
            return True, "Payment processed successfully"
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error processing payment: {str(e)}")
            return False, str(e)
    
    def _handle_subscription_update(
        self, 
        subscription_data: Dict[str, Any], 
        payment_method: str
    ) -> Tuple[bool, str]:
        """Handle subscription update (e.g., renewal)"""
        try:
            subscription_id = subscription_data.get('id')
            status = subscription_data.get('status')
            
            if not subscription_id or not status:
                return False, "Missing subscription information"
            
            # Find the subscription in our database
            subscription = UserSubscription.query.filter_by(
                payment_id=subscription_id,
                payment_method=payment_method
            ).first()
            
            if not subscription:
                return False, "Subscription not found"
            
            if status in ['active', 'trialing']:
                # Update subscription dates
                subscription.status = 'active'
                subscription.cancel_at_period_end = False
                
                # Update period based on the subscription data
                current_period_end = subscription_data.get('current_period_end')
                if current_period_end:
                    subscription.current_period_end = datetime.fromtimestamp(current_period_end)
                
                db.session.commit()
                return True, "Subscription updated successfully"
            
            return True, "No action needed for this subscription status"
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error updating subscription: {str(e)}")
            return False, str(e)
    
    def _handle_subscription_cancellation(
        self, 
        subscription_data: Dict[str, Any], 
        payment_method: str
    ) -> Tuple[bool, str]:
        """Handle subscription cancellation"""
        try:
            subscription_id = subscription_data.get('id')
            
            if not subscription_id:
                return False, "Missing subscription ID"
            
            # Find and update the subscription
            subscription = UserSubscription.query.filter_by(
                payment_id=subscription_id,
                payment_method=payment_method
            ).first()
            
            if not subscription:
                return False, "Subscription not found"
            
            # Mark as cancelled
            subscription.status = 'canceled'
            subscription.updated_at = datetime.utcnow()
            
            db.session.commit()
            return True, "Subscription cancelled successfully"
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error cancelling subscription: {str(e)}")
            return False, str(e)
    
    def _handle_failed_payment(
        self, 
        payment_data: Dict[str, Any], 
        payment_method: str
    ) -> Tuple[bool, str]:
        """Handle failed payment"""
        try:
            payment_id = payment_data.get('id')
            
            if not payment_id:
                return False, "Missing payment ID"
            
            # Find the payment in our database
            payment = Payment.query.filter_by(
                payment_id=payment_id,
                payment_method=payment_method
            ).first()
            
            if not payment:
                return False, "Payment not found"
            
            # Update payment status
            payment.status = 'failed'
            payment.updated_at = datetime.utcnow()
            
            # If this was for a subscription, mark it as past due
            if payment.subscription_id:
                subscription = UserSubscription.query.get(payment.subscription_id)
                if subscription:
                    subscription.status = 'past_due'
                    subscription.updated_at = datetime.utcnow()
            
            db.session.commit()
            return True, "Payment marked as failed"
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error processing failed payment: {str(e)}")
            return False, str(e)