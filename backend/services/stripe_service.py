import stripe
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from config import settings
from models.user import User

stripe.api_key = settings.STRIPE_SECRET_KEY


def _stripe_available():
    return bool(settings.STRIPE_SECRET_KEY)


async def create_checkout_session(user: User, price_id: str, success_url: str, cancel_url: str):
    if not _stripe_available():
        raise ValueError("Stripe is not configured. Add STRIPE_SECRET_KEY to your .env file.")

    customer_id = user.stripe_customer_id
    if not customer_id:
        customer = stripe.Customer.create(email=user.email, name=user.full_name)
        customer_id = customer.id
    return stripe.checkout.Session.create(
        customer=customer_id,
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url=success_url,
        cancel_url=cancel_url,
        allow_promotion_codes=True
    )


async def handle_webhook(event: dict, db: AsyncSession):
    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        customer_id = session.get("customer")
        if customer_id:
            result = await db.execute(select(User).where(User.stripe_customer_id == customer_id))
            user = result.scalar_one_or_none()
            if not user:
                customer = stripe.Customer.retrieve(customer_id)
                result2 = await db.execute(select(User).where(User.email == customer["email"]))
                user = result2.scalar_one_or_none()
            if user:
                user.is_premium = True
                user.stripe_customer_id = customer_id
                await db.commit()
    elif event["type"] in ("customer.subscription.deleted", "customer.subscription.paused"):
        sub = event["data"]["object"]
        customer_id = sub.get("customer")
        if customer_id:
            result = await db.execute(select(User).where(User.stripe_customer_id == customer_id))
            user = result.scalar_one_or_none()
            if user:
                user.is_premium = False
                await db.commit()
