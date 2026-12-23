"""pay.py - money. Stripe keeps the bank cards. We only ask: did this person pay?"""
import hashlib
import hmac
import os
import time

import requests

import db

KEY = os.getenv("STRIPE_KEY") or ""
PRICE = os.getenv("STRIPE_PRICE") or ""
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET") or ""
STRIPE = os.getenv("STRIPE_ADDRESS") or "https://api.stripe.com"
SITE = os.getenv("SITE_URL") or "http://localhost:8000"
READY = bool(KEY and PRICE)        # the webhook secret is for the live server (Step 53)
INTRO_CENTS = int(os.getenv("INTRO_PRICE_CENTS") or 499)   # welcome gift: 4.99 € first month
INTRO_READY = READY and INTRO_CENTS > 0


def stripe(method, path, **data):
    """Send one message to Stripe."""
    reply = requests.request(method, f"{STRIPE}/v1/{path}", auth=(KEY, ""), timeout=20,
                             **({"params": data} if method == "GET" else {"data": data}))
    if not reply.ok:
        raise RuntimeError(f"Stripe said no: {reply.text[:300]}")
    return reply.json()


def customer_of(user):
    """Every member gets one customer number at Stripe."""
    if user["stripe_customer"]:
        return user["stripe_customer"]
    new = stripe("POST", "customers", email=user["email"],
                 **{"metadata[user_id]": user["id"]})["id"]
    db.do("UPDATE users SET stripe_customer = %s WHERE id = %s AND stripe_customer IS NULL",
          new, user["id"])
    return db.one("SELECT stripe_customer FROM users WHERE id = %s",
                  user["id"])["stripe_customer"]


def welcome_coupon():
    """A Stripe coupon: the first month costs INTRO_CENTS (4.99 €) instead of the full price.
    We make it at Stripe the first time we need it."""
    price = stripe("GET", "prices/" + PRICE)
    off = price["unit_amount"] - INTRO_CENTS
    name = f"lumi-welcome-{off}-{price['currency']}"
    try:
        return stripe("GET", "coupons/" + name)["id"]
    except RuntimeError:                                  # not there yet: make it
        return stripe("POST", "coupons", id=name, amount_off=off, currency=price["currency"],
                      duration="once", name="Welcome gift: first month")["id"]


def pay_page(user, intro=False):
    """The page where a member types their bank card. It is Stripe's page, not ours.
    intro=True: new members in their first hours get the welcome gift."""
    extra = {"discounts[0][coupon]": welcome_coupon()} if intro and INTRO_READY else {}
    return stripe("POST", "checkout/sessions", mode="subscription",
                  customer=customer_of(user), success_url=SITE + "/?paid=yes",
                  cancel_url=SITE + "/",
                  **{"line_items[0][price]": PRICE, "line_items[0][quantity]": 1}, **extra)["url"]


def manage_page(user):
    """The page where a member can change the card, get invoices or cancel."""
    return stripe("POST", "billing_portal/sessions", customer=customer_of(user),
                  return_url=SITE + "/")["url"]


def really_from_stripe(body, header):
    """Check the secret stamp, so nobody can send a fake 'I paid!' message."""
    parts = [p.split("=", 1) for p in header.split(",") if "=" in p]
    when = next((v for k, v in parts if k == "t"), "0")
    stamps = [v for k, v in parts if k == "v1"]
    if not when.isdigit() or abs(time.time() - int(when)) > 300:
        return False                                      # too old
    right = hmac.new(WEBHOOK_SECRET.encode(), when.encode() + b"." + body,
                     hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(right, s) for s in stamps)


def refresh_plan(customer):
    """Ask Stripe: is this customer paying today? Then write it down."""
    subs = stripe("GET", "subscriptions", customer=customer, status="all", limit=20)["data"]
    paying = any(s["status"] in ("active", "trialing") for s in subs)
    db.do("UPDATE users SET plan = %s WHERE stripe_customer = %s",
          "pro" if paying else "free", customer)


def stop_paying(user):
    """Cancel everything now. We use this when somebody deletes the account."""
    if user["stripe_customer"] and KEY:
        subs = stripe("GET", "subscriptions", customer=user["stripe_customer"],
                      status="all", limit=20)["data"]
        for s in subs:
            if s["status"] not in ("canceled", "incomplete_expired"):
                stripe("DELETE", "subscriptions/" + s["id"])
