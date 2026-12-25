"""pay.py - money. Stripe keeps the bank cards. We only ask: did this person pay?"""
import hashlib
import hmac
import os
import time

import requests

KEY = os.getenv("STRIPE_KEY") or ""
PRICE = os.getenv("STRIPE_PRICE") or ""              # Premium Monthly (9.99 € a month)
PRICE_YEAR = os.getenv("STRIPE_PRICE_YEAR") or ""    # Premium Annual (79.99 € a year)
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET") or ""
STRIPE = os.getenv("STRIPE_ADDRESS") or "https://api.stripe.com"
SITE = os.getenv("SITE_URL") or "http://localhost:8000"
READY = bool(KEY and PRICE)        # the webhook secret is for the live server (Step 53)
INTRO_CENTS = int(os.getenv("INTRO_PRICE_CENTS") or 499)   # welcome gift: 4.99 € first month
INTRO_READY = READY and INTRO_CENTS > 0
YEAR_READY = READY and bool(PRICE_YEAR)
LIVE = ("active", "trialing")                         # a subscription that gives Premium today


def stripe(method, path, **data):
    """Send one message to Stripe."""
    reply = requests.request(method, f"{STRIPE}/v1/{path}", auth=(KEY, ""), timeout=20,
                             **({"params": data} if method == "GET" else {"data": data}))
    if not reply.ok:
        raise RuntimeError(f"Stripe said no: {reply.text[:300]}")
    return reply.json()


def customer_of(user):
    """Every member gets one customer number at Stripe."""
    import db                     # here, so the tests can read this file without a database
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


def live_subscriptions(customer):
    """The subscriptions of this customer that still give Premium today."""
    subs = stripe("GET", "subscriptions", customer=customer, status="all", limit=20)["data"]
    return [s for s in subs if s["status"] in LIVE]


def pay_page(user, intro=False, plan="month"):
    """The page where a member types their bank card. It is Stripe's page, not ours.
    plan="month" (9.99 € a month) or "year" (79.99 € a year).
    intro=True: new members in their first hours get the welcome gift (monthly plan only)."""
    customer = customer_of(user)
    if live_subscriptions(customer):         # already paying (maybe in another tab): no 2nd subscription
        return manage_page(user)
    yearly = plan == "year" and YEAR_READY
    extra = {"discounts[0][coupon]": welcome_coupon()} if intro and INTRO_READY and not yearly else {}
    return stripe("POST", "checkout/sessions", mode="subscription",
                  customer=customer, success_url=SITE + "/?paid=yes",
                  cancel_url=SITE + "/pricing",
                  **{"line_items[0][price]": PRICE_YEAR if yearly else PRICE,
                     "line_items[0][quantity]": 1,
                     "metadata[plan]": "year" if yearly else "month",
                     "subscription_data[metadata][user_id]": user["id"]}, **extra)["url"]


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


def plan_facts(subs):
    """From Stripe's list: the plan to give, monthly or yearly, when it renews, if it is cancelled.
    Always the whole truth from Stripe, so the same message twice changes nothing."""
    live = [s for s in subs if s["status"] in LIVE]
    if not live:
        last = max(subs, key=lambda s: s.get("created") or 0, default=None)
        return {"plan": "free", "interval": None, "price": None, "renews": None, "cancels": False,
                "status": last["status"] if last else None}
    s = max(live, key=lambda s: s.get("created") or 0)              # the newest one that pays
    item = (s.get("items") or {}).get("data", [{}])[0]
    price = item.get("price") or {}
    ends = s.get("current_period_end") or item.get("current_period_end")   # older / newer Stripe
    return {"plan": "pro", "interval": (price.get("recurring") or {}).get("interval"),
            "price": price.get("id"), "renews": ends, "status": s["status"],
            "cancels": bool(s.get("cancel_at_period_end") or s.get("cancel_at"))}


def refresh_plan(customer):
    """Ask Stripe: is this customer paying today, and how? Then write it down."""
    import db
    subs = stripe("GET", "subscriptions", customer=customer, status="all", limit=20)["data"]
    f = plan_facts(subs)
    db.do("UPDATE users SET plan = %s, plan_interval = %s, plan_price = %s, plan_status = %s, "
          "plan_renews = to_timestamp(%s), plan_cancels = %s WHERE stripe_customer = %s",
          f["plan"], f["interval"], f["price"], f["status"], f["renews"], f["cancels"], customer)


def stop_paying(user):
    """Cancel everything now. We use this when somebody deletes the account."""
    if user["stripe_customer"] and KEY:
        subs = stripe("GET", "subscriptions", customer=user["stripe_customer"],
                      status="all", limit=20)["data"]
        for s in subs:
            if s["status"] not in ("canceled", "incomplete_expired"):
                stripe("DELETE", "subscriptions/" + s["id"])
