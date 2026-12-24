"""costs.py - the AI money diary. Every AI call writes ONE line: which feature, which model,
how many tokens went in and out, how long it took, and what it cost.

Two kinds of cost, never mixed up:
  * cost_reported  = the real cost the AI company told us (OpenRouter sends it). Trust this one.
  * cost_estimated = tokens x OUR price table (ai_prices). A guess, for when no real cost came.
We never save the question or the answer here: only numbers.

This file does not open the database by itself, so the tests and the exam scripts
(evaluate.py) still work on a computer without a database."""
import os
import threading
import time

PRICES_SECONDS = 300                     # read the price table again every 5 minutes
_prices, _prices_at, _lock = {}, 0.0, threading.Lock()


def has_db():
    return bool(os.getenv("DATABASE_URL"))


def usage_numbers(usage):
    """Read the token numbers and the real cost from an AI reply's 'usage' part.
    Works with OpenAI, OpenRouter and Ollama. Missing numbers become 0 / None."""
    if usage is None:
        return 0, 0, None
    get = (usage.get if isinstance(usage, dict) else lambda k, d=None: getattr(usage, k, d))
    tokens_in = int(get("prompt_tokens", 0) or 0)
    tokens_out = int(get("completion_tokens", 0) or 0)
    cost = get("cost", None)                 # OpenRouter: the real price of this call, in USD
    try:
        cost = float(cost) if cost is not None else None
    except (TypeError, ValueError):
        cost = None
    return tokens_in, tokens_out, cost


def estimate(tokens_in, tokens_out, price):
    """tokens x price. price = (USD per 1 million input tokens, USD per 1 million output tokens).
    No price known = None (we say "unknown", we never guess 0)."""
    if not price:
        return None
    return round(tokens_in * price[0] / 1e6 + tokens_out * price[1] / 1e6, 8)


def price_of(model):
    """The price from our table, kept in memory for 5 minutes."""
    global _prices, _prices_at
    with _lock:
        if time.time() - _prices_at > PRICES_SECONDS:
            try:
                import db
                _prices = {r["model"]: (float(r["usd_in_per_million"]), float(r["usd_out_per_million"]))
                           for r in db.many("SELECT * FROM ai_prices")}
            except Exception as error:
                print(f"Price table not read: {type(error).__name__}", flush=True)
            _prices_at = time.time()
        return _prices.get(model)


# a running count in memory (the evaluation reads it, even without a database)
TALLY = {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_reported": 0.0, "with_cost": 0}


def record(feature, model, tokens_in, tokens_out, cost_reported, seconds, ok,
           user_id=None, job_id=None, local=False):
    """Write one line in the money diary. Never stops the app if it fails."""
    with _lock:
        TALLY["calls"] += 1
        TALLY["tokens_in"] += tokens_in
        TALLY["tokens_out"] += tokens_out
        if cost_reported is not None:
            TALLY["cost_reported"] += cost_reported
            TALLY["with_cost"] += 1
    if not has_db():
        return
    try:
        import db
        estimated = 0.0 if local else estimate(tokens_in, tokens_out, price_of(model))
        db.do("INSERT INTO ai_usage (feature, model, user_id, job_id, tokens_in, tokens_out, "
              "cost_reported, cost_estimated, ms, ok) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
              feature or "other", model, user_id, job_id, tokens_in, tokens_out, cost_reported,
              estimated, int(seconds * 1000), ok)
    except Exception as error:
        print(f"AI usage not saved: {type(error).__name__}", flush=True)


# ---------- the price table ----------

def set_price(model, usd_in, usd_out, source="typed by hand"):
    import db
    db.do("INSERT INTO ai_prices (model, usd_in_per_million, usd_out_per_million, source) "
          "VALUES (%s, %s, %s, %s) ON CONFLICT (model) DO UPDATE SET usd_in_per_million = "
          "EXCLUDED.usd_in_per_million, usd_out_per_million = EXCLUDED.usd_out_per_million, "
          "source = EXCLUDED.source, updated = now()", model, usd_in, usd_out, source)


def fetch_prices(models):
    """Ask OpenRouter's public model list for today's prices (no key needed).
    OpenRouter gives USD per ONE token; we keep USD per ONE MILLION tokens."""
    import requests
    found = {}
    for m in requests.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]:
        if m["id"] in models:
            p = m.get("pricing") or {}
            found[m["id"]] = (float(p.get("prompt") or 0) * 1e6, float(p.get("completion") or 0) * 1e6)
    for model, (usd_in, usd_out) in found.items():
        set_price(model, usd_in, usd_out, "openrouter.ai/api/v1/models")
    return found


# ---------- reports (admin.py costs, and the dashboard later) ----------

def report(days=30):
    """The numbers for one period. Every number comes from the ai_usage table."""
    import db
    since = f"now() - make_interval(days => {int(days)})"
    total = db.one(f"""SELECT count(*) AS calls, count(*) FILTER (WHERE NOT ok) AS failed,
        coalesce(sum(tokens_in), 0) AS tokens_in, coalesce(sum(tokens_out), 0) AS tokens_out,
        sum(cost_reported) AS reported, count(cost_reported) AS with_reported,
        sum(cost_estimated) AS estimated, count(cost_estimated) AS with_estimated,
        sum(coalesce(cost_reported, cost_estimated)) AS best
        FROM ai_usage WHERE at > {since}""")
    by_model = db.many(f"""SELECT model, count(*) AS calls, sum(tokens_in) AS tokens_in,
        sum(tokens_out) AS tokens_out, sum(cost_reported) AS reported,
        sum(cost_estimated) AS estimated FROM ai_usage WHERE at > {since}
        GROUP BY model ORDER BY count(*) DESC""")
    # one "answer" = one job: a tutor answer or one quiz (a quiz needs many AI calls)
    by_feature = db.many(f"""SELECT feature, count(DISTINCT job_id) AS jobs, count(*) AS calls,
        sum(tokens_in + tokens_out) AS tokens, sum(coalesce(cost_reported, cost_estimated)) AS cost,
        sum(coalesce(cost_reported, cost_estimated)) / nullif(count(DISTINCT job_id), 0) AS per_job,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY ms) AS ms_median
        FROM ai_usage WHERE at > {since} GROUP BY feature ORDER BY feature""")
    by_day = db.many(f"""SELECT at::date AS day, count(*) AS calls,
        sum(tokens_in + tokens_out) AS tokens, sum(coalesce(cost_reported, cost_estimated)) AS cost
        FROM ai_usage WHERE at > {since} GROUP BY 1 ORDER BY 1""")
    by_month = db.many("""SELECT to_char(at, 'YYYY-MM') AS month, count(*) AS calls,
        sum(tokens_in + tokens_out) AS tokens, sum(coalesce(cost_reported, cost_estimated)) AS cost
        FROM ai_usage GROUP BY 1 ORDER BY 1 DESC LIMIT 12""")
    by_user = db.many(f"""SELECT coalesce(u.email, '(deleted or system)') AS who, u.plan,
        count(*) AS calls, sum(a.tokens_in + a.tokens_out) AS tokens,
        sum(coalesce(a.cost_reported, a.cost_estimated)) AS cost
        FROM ai_usage a LEFT JOIN users u ON u.id = a.user_id WHERE a.at > {since}
        GROUP BY 1, 2 ORDER BY 5 DESC NULLS LAST LIMIT 10""")
    missing = [r["model"] for r in db.many(f"""SELECT DISTINCT model FROM ai_usage
        WHERE at > {since} AND cost_reported IS NULL AND cost_estimated IS NULL""")]
    return {"days": days, "total": total, "by_model": by_model, "by_feature": by_feature,
            "by_day": by_day, "by_month": by_month, "by_user": by_user, "no_price": missing}


def money(value):
    return "unknown" if value is None else f"${float(value):.6f}"
