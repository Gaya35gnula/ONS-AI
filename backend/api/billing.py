from __future__ import annotations

import os
from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.models.organization import Organization

router = APIRouter(prefix="/api/billing", tags=["billing"])


def _stripe():
    import stripe as _stripe_lib
    key = os.getenv("STRIPE_SECRET_KEY", "")
    if not key:
        raise HTTPException(status_code=501, detail="Stripe not configured")
    _stripe_lib.api_key = key
    return _stripe_lib


@router.get("/subscription")
def get_subscription(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    org_id = auth["org_id"]
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    stripe_customer_id = getattr(org, "stripe_customer_id", None)
    subscription_status = getattr(org, "subscription_status", None) or "free"
    plan = getattr(org, "plan", None) or "free"

    return {
        "plan": plan,
        "status": subscription_status,
        "stripe_customer_id": stripe_customer_id,
    }


@router.post("/create-checkout-session")
def create_checkout_session(
    db: Session = Depends(get_db),
    auth: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    stripe = _stripe()
    org_id = auth["org_id"]
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    price_id = os.getenv("STRIPE_PRICE_ID", "")
    if not price_id:
        raise HTTPException(status_code=501, detail="Stripe price not configured")

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")

    stripe_customer_id = getattr(org, "stripe_customer_id", None)
    customer_kwargs: Dict[str, Any] = {}
    if stripe_customer_id:
        customer_kwargs["customer"] = stripe_customer_id
    else:
        customer_kwargs["customer_email"] = auth.get("email", "")

    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=f"{frontend_url}/billing?success=1",
        cancel_url=f"{frontend_url}/billing?cancelled=1",
        metadata={"org_id": str(org_id)},
        **customer_kwargs,
    )

    return {"checkout_url": session.url}


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stripe = _stripe()
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = event.get("type", "")

    if event_type == "checkout.session.completed":
        session_obj = event["data"]["object"]
        org_id = (session_obj.get("metadata") or {}).get("org_id")
        customer_id = session_obj.get("customer")
        if org_id:
            org = db.query(Organization).filter(Organization.id == org_id).first()
            if org:
                if hasattr(org, "stripe_customer_id"):
                    org.stripe_customer_id = customer_id
                if hasattr(org, "subscription_status"):
                    org.subscription_status = "active"
                if hasattr(org, "plan"):
                    org.plan = "pro"
                db.commit()

    elif event_type in ("customer.subscription.deleted", "customer.subscription.paused"):
        sub = event["data"]["object"]
        customer_id = sub.get("customer")
        if customer_id and hasattr(Organization, "stripe_customer_id"):
            org = db.query(Organization).filter(Organization.stripe_customer_id == customer_id).first()
            if org:
                if hasattr(org, "subscription_status"):
                    org.subscription_status = "cancelled"
                if hasattr(org, "plan"):
                    org.plan = "free"
                db.commit()

    return {"status": "ok"}
