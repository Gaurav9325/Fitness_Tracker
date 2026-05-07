from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models.user import User
from schemas.schemas import CheckoutRequest
from routers.auth import current_user
from services.stripe_service import create_checkout_session, handle_webhook
import stripe
from config import settings

router = APIRouter()


@router.get("/config")
async def subscription_config():
    """Returns public subscription config — used by frontend to get price IDs."""
    return {
        "stripe_enabled": bool(settings.STRIPE_SECRET_KEY),
        "price_id": settings.STRIPE_PRO_PRICE_ID or "",
        "price_label": "$9.99/month",
        "plan_name": "FitPro Pro"
    }


@router.post("/checkout")
async def checkout(body: CheckoutRequest, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(503, "Payments not configured. Add STRIPE_SECRET_KEY to .env to enable.")
    try:
        session = await create_checkout_session(
            user=u, price_id=body.price_id,
            success_url=body.success_url, cancel_url=body.cancel_url
        )
        return {"checkout_url": session.url}
    except Exception as e:
        raise HTTPException(503, f"Payment service error: {str(e)}")


@router.post("/webhook")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.STRIPE_WEBHOOK_SECRET)
    except Exception as e:
        raise HTTPException(400, str(e))
    await handle_webhook(event, db)
    return {"received": True}


@router.get("/status")
async def subscription_status(u: User = Depends(current_user)):
    return {"is_premium": u.is_premium, "stripe_customer_id": u.stripe_customer_id}


@router.post("/portal")
async def billing_portal(u: User = Depends(current_user)):
    import stripe as s
    s.api_key = settings.STRIPE_SECRET_KEY
    if not u.stripe_customer_id:
        raise HTTPException(400, "No subscription found")
    session = s.billing_portal.Session.create(
        customer=u.stripe_customer_id,
        return_url=f"{settings.FRONTEND_URL}/settings.html"
    )
    return {"portal_url": session.url}
