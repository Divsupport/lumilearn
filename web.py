"""web.py - the front desk. It greets people and writes down jobs. It never does slow work."""
import hashlib
import os
import secrets
from pathlib import Path
from urllib.parse import quote

from psycopg.types.json import Jsonb
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

import auth
import db
import job
import pay
import leads
import track

# Free members: 3 uploads (quizzes) and 5 questions to Lumi a day. Premium (pro): no limit.
FREE_UPLOADS = int(os.getenv("FREE_UPLOADS_PER_DAY") or 3)
FREE_QUESTIONS = int(os.getenv("FREE_QUESTIONS_PER_DAY") or os.getenv("FREE_PER_DAY") or 5)
EVERYBODY = int(os.getenv("ALL_PER_DAY") or 500)      # all FREE members together: guards your bill
MAX_MB_FREE = int(os.getenv("MAX_MB_FREE") or 30)     # the biggest file for free members
MAX_MB_PRO = int(os.getenv("MAX_MB_PRO") or 100)      # the biggest file for premium members
# questions in ONE quiz (one upload). Free: 15. Premium: no 15 limit, only a big safety
# number so one quiz cannot keep Lumi busy for hours. The server checks it, not the page.
FREE_MAX_QUESTIONS = int(os.getenv("FREE_MAX_QUESTIONS") or 15)
PRO_MAX_QUESTIONS = int(os.getenv("PRO_MAX_QUESTIONS") or 100)
IDLE = int(os.getenv("IDLE_MINUTES") or 30)           # no clicks for 30 minutes = logged out
OFFER_HOURS = int(os.getenv("OFFER_HOURS") or 2)      # new members: a cheaper first month
SAFE_COOKIE = pay.SITE.startswith("https")
HERE = Path(__file__).parent


def answer(data, status=200):
    return JSONResponse(data, status)


def problem(text, status=400):
    return JSONResponse({"error": text}, status)


# ---------- passwords and the "who are you" cookie ----------

def scramble(password, salt=None):
    """Never keep a real password. Keep a scrambled one that cannot be unscrambled."""
    salt = salt or secrets.token_hex(16)
    mess = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return f"{salt}:{mess.hex()}"


def short(token):
    return hashlib.sha256(token.encode()).hexdigest()


def who(request):
    """Look at the cookie and find the member. None = a stranger.
    Nothing for 30 minutes (IDLE)? Then the cookie does not work any more."""
    token = request.cookies.get("session", "")
    if not token:
        return None
    user = db.one("""SELECT u.*, s.seen < now() - interval '1 minute' AS stale
                     FROM users u JOIN sessions s ON s.user_id = u.id
                     WHERE s.token = %s AND s.ends > now()
                     AND s.seen > now() - make_interval(mins => %s)""", short(token), IDLE)
    if user and user["stale"]:                        # write "seen now" once a minute
        db.do("UPDATE sessions SET seen = now() WHERE token = %s", short(token))
    return user


def let_in(user_id, reply=None):
    token = secrets.token_urlsafe(32)
    db.do("INSERT INTO sessions (token, user_id, ends) VALUES (%s, %s, now() + interval '30 days')",
          short(token), user_id)
    reply = reply or answer({"ok": True})
    reply.set_cookie("session", token, max_age=30 * 86400, httponly=True,
                     secure=SAFE_COOKIE, samesite="lax")
    return reply


def too_often(key, limit, minutes):
    """Stops robots that try again and again."""
    db.do("INSERT INTO hits (who) VALUES (%s)", key)
    row = db.one("SELECT count(*) AS n FROM hits WHERE who = %s "
                 "AND at > now() - make_interval(mins => %s)", key, minutes)
    return row["n"] > limit


def takes_json(work):
    """Read the message first, then do the work in a side thread so nobody waits."""
    async def handler(request):
        try:
            data = await request.json()
            assert isinstance(data, dict)
        except (ValueError, AssertionError):
            return problem("I could not read that message.")
        return await run_in_threadpool(work, request, data)
    return handler


def logout(request):
    user = who(request)
    if user:
        track.note(user["id"], user["email"], "logout")
    db.do("DELETE FROM sessions WHERE token = %s", short(request.cookies.get("session", "")))
    reply = answer({"ok": True})
    reply.delete_cookie("session")
    return reply


# ---------- jobs ----------

def used_today(line, user_id=None, action=None):
    """For a member: how many jobs in their free set (since it started). Broken jobs do not count.
    Without a member: how many jobs everybody sent today."""
    if user_id:
        since = track.window(line, user_id, action)[0]
        return line.execute("SELECT count(*) AS n FROM jobs WHERE created >= %s AND status <> 'failed' "
                            "AND user_id = %s AND action = %s", (since, user_id, action)).fetchone()["n"]
    return line.execute("SELECT count(*) AS n FROM jobs WHERE created >= date_trunc('day', now())"
                        ).fetchone()["n"]


def wait_seconds(line, user_id, action):
    """0 if the member still has some left. If not: seconds until the 24-hour clock ends."""
    allowed = uploads_allowed(line, user_id) if action == "quiz" else questions_allowed(line, user_id)
    if used_today(line, user_id, action) < allowed:
        return 0
    return track.start_wait(line, user_id, action)


def uploads_allowed(line, user_id):
    """3 free uploads a day, plus the ones won by watching ads (3 ads = 1 upload)."""
    return FREE_UPLOADS + track.ads_today(line, user_id, "upload")[1]


def questions_allowed(line, user_id):
    """5 free questions a day, plus the ones won by watching ads (3 ads = 1 question)."""
    return FREE_QUESTIONS + track.ads_today(line, user_id, "question")[1]


def limit_reached(kind, line, user_id):
    """The 'you used your free ...' answer. The page shows a nice popup for it."""
    if kind == "uploads":
        text = (f"You used your {FREE_UPLOADS} free uploads for today. "
                "Go Premium for unlimited uploads, or wait for the 24-hour timer.")
    else:
        text = (f"You asked your {FREE_QUESTIONS} free questions for today. "
                "Go Premium for unlimited questions, or wait for the 24-hour timer.")
    return JSONResponse({"error": text, "limit": kind,
                         "tomorrow_in": wait_seconds(line, user_id,
                                                     "quiz" if kind == "uploads" else "ask")}, 429)


def me(request):
    user = who(request)
    about = {"name": job.NAME, "emoji": job.EMOJI, "color": job.COLOR, "tagline": job.TAGLINE,
             "warning": job.WARNING, "price": job.PRICE, "actions": job.ACTIONS,
             "free": FREE_UPLOADS, "free_uploads": FREE_UPLOADS,
             "free_questions": FREE_QUESTIONS, "pro": "unlimited", "can_pay": pay.READY,
             "max_mb": MAX_MB_PRO, "max_mb_free": MAX_MB_FREE, "max_mb_pro": MAX_MB_PRO,
             "free_max_questions": FREE_MAX_QUESTIONS, "pro_max_questions": PRO_MAX_QUESTIONS,
             "intro_price": job.INTRO_PRICE, "offer_hours": OFFER_HOURS,
             "price_year": job.PRICE_YEAR, "year_monthly": job.YEAR_MONTHLY,
             "year_save": job.YEAR_SAVE, "can_pay_year": pay.YEAR_READY,
             "google": auth.GOOGLE_READY, "idle_minutes": IDLE, "cards": hasattr(job, "CARDS")}
    if not user:
        return answer({"app": about, "user": None})
    uploads = questions = ads = all_uploads = all_questions = None   # None = unlimited (premium)
    tomorrow_in = questions_in = 0                                    # the 24-hour clocks
    with db.pool.connection() as line:
        lead = line.execute("SELECT full_name FROM profiles WHERE user_id = %s",
                            (user["id"],)).fetchone()          # the name from "About you"
        if user["plan"] != "pro":
            all_uploads = uploads_allowed(line, user["id"])
            all_questions = questions_allowed(line, user["id"])
            uploads = max(0, all_uploads - used_today(line, user["id"], "quiz"))
            questions = max(0, all_questions - used_today(line, user["id"], "ask"))
            ads = {"upload": track.ads_info(line, user["id"], "upload"),
                   "question": track.ads_info(line, user["id"], "question")}
            tomorrow_in = wait_seconds(line, user["id"], "quiz")
            questions_in = wait_seconds(line, user["id"], "ask")
    return answer({"app": about, "user": {
        "email": user["email"], "plan": user["plan"], "google": user["google"],
        "plan_interval": user.get("plan_interval"), "plan_cancels": user.get("plan_cancels"),
        "plan_renews": user["plan_renews"].isoformat() if user.get("plan_renews") else None,
        "left": uploads, "uploads_left": uploads, "questions_left": questions,
        "uploads_total": all_uploads, "questions_total": all_questions,
        "tomorrow_in": tomorrow_in, "questions_in": questions_in, "offer_left": offer_left(user), "ads": ads,
        "remember": track.remember(user),
        "name": lead["full_name"] if lead else None,
        "ask_profile": lead is None,          # no "About you" yet (new or older member): ask once
        "max_mb": MAX_MB_PRO if user["plan"] == "pro" else MAX_MB_FREE,
        "max_questions": PRO_MAX_QUESTIONS if user["plan"] == "pro" else FREE_MAX_QUESTIONS}})


def offer_left(user):
    """Seconds left of the welcome gift (a cheaper first month). 0 = no gift."""
    if user["plan"] == "pro" or not pay.INTRO_READY:
        return 0
    row = db.one("SELECT extract(epoch FROM created + make_interval(hours => %s) - now()) "
                 "AS s FROM users WHERE id = %s", OFFER_HOURS, user["id"])
    return max(0, int(row["s"]))


async def new_job(request):
    user = await run_in_threadpool(who, request)
    if not user:
        return problem("Please log in first.", 401)
    pro = user["plan"] == "pro"
    max_mb = MAX_MB_PRO if pro else MAX_MB_FREE              # free 30 MB, premium 100 MB
    too_big = (f"This file is too big. The biggest file you can send is {max_mb} MB."
               + ("" if pro else f" Go Premium to send files up to {MAX_MB_PRO} MB."))
    if int(request.headers.get("content-length") or 0) > (max_mb + 1) * 1024 * 1024:
        return JSONResponse({"error": too_big, "too_big": True}, 413)
    inputs, files = {}, []
    async with request.form(max_files=5, max_fields=20, max_part_size=400_000) as form:
        action = str(form.get("action", ""))
        if action not in job.ACTIONS:
            return problem("I do not know this action.")
        for field in job.ACTIONS[action]["fields"]:
            name, value = field["name"], form.get(field["name"])
            if field["type"] == "file":
                data = await value.read() if hasattr(value, "read") else b""
                if len(data) > max_mb * 1024 * 1024:     # check the real size too
                    return JSONResponse({"error": too_big, "too_big": True}, 413)
                if data:
                    files.append((name, os.path.basename(value.filename or "file")[-100:], data))
                elif field.get("must"):
                    return problem(f'Please add: {field["label"]}')
            else:
                value = str(value or "").strip()
                if field.get("must") and not value:
                    return problem(f'Please fill in: {field["label"]}')
                if field["type"] == "choice" and value not in field["options"]:
                    return problem(f'Please choose: {field["label"]}')
                inputs[name] = value[:field.get("max", 20000)]
    return await run_in_threadpool(save_job, user, action, inputs, files)


def save_job(user, action, inputs, files):
    pro = user["plan"] == "pro"
    if action == "quiz":                  # how many questions in this quiz? checked here
        most = PRO_MAX_QUESTIONS if pro else FREE_MAX_QUESTIONS
        asked = str(inputs.get("how_many", "5")).strip()
        number = int(asked) if asked.isdigit() else 5
        if number < 1:
            return problem("Please ask for at least 1 question.")
        if number > most:
            return problem(f"The free plan makes up to {FREE_MAX_QUESTIONS} questions per file. "
                           f"Go Premium for up to {PRO_MAX_QUESTIONS}." if not pro else
                           f"Please ask for {PRO_MAX_QUESTIONS} questions or fewer per file.")
        inputs["how_many"], inputs["max_questions"] = str(number), str(most)   # the worker obeys this
    with db.pool.connection() as line:
        # lock this member's row: two clicks at the same time cannot cheat the limit
        line.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user["id"],))
        if not pro:                       # premium = unlimited. free = 3 uploads, 5 questions
            if action == "quiz" and used_today(line, user["id"], "quiz") >= uploads_allowed(
                    line, user["id"]):
                return limit_reached("uploads", line, user["id"])
            if action == "ask" and used_today(line, user["id"], "ask") >= questions_allowed(
                    line, user["id"]):
                return limit_reached("questions", line, user["id"])
            if used_today(line) >= EVERYBODY:
                return problem("The app is very busy today. Please come back tomorrow.", 503)
        # quick questions to Lumi skip ahead of long quizzes, and premium goes first
        urgent = pro or action == "ask"
        new = line.execute("INSERT INTO jobs (user_id, action, inputs, urgent) "
                           "VALUES (%s, %s, %s, %s) RETURNING id",
                           (user["id"], action, Jsonb(inputs), urgent)).fetchone()["id"]
        for field, name, data in files:
            line.execute("INSERT INTO files (job_id, side, field, name, data) "
                         "VALUES (%s, 'in', %s, %s, %s)", (new, field, name, data))
        if not pro and action in ("quiz", "ask"):
            wait_seconds(line, user["id"], action)   # that was the last free one? the 24-hour clock starts now
    # Lumi's diary: what they sent, and remember it as their last input
    if action == "ask":
        said = inputs.get("question") or next(iter(inputs.values()), "")
        track.note(user["id"], user["email"], "question", said, last_input=said)
    else:
        said = ", ".join(name for _, name, _ in files) or next(iter(inputs.values()), "")
        track.note(user["id"], user["email"], "upload",
                   f"{said} · {inputs.get('how_many', '?')} questions", last_input=said)
    return answer({"id": new})


def see_job(request):
    user = who(request)
    row = user and db.one("""SELECT id, action, status, result, error,
        (SELECT count(*) FROM jobs b WHERE b.status = 'waiting' AND b.id < a.id) AS before
        FROM jobs a WHERE id = %s AND user_id = %s""", request.path_params["id"], user["id"])
    if not row:
        return problem("Not found.", 404)
    row["files"] = db.many("SELECT id, name FROM files WHERE job_id = %s AND side = 'out' "
                           "ORDER BY id", row["id"])
    return answer(row)


def my_jobs(request):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    rows = db.many("SELECT id, action, status, created FROM jobs WHERE user_id = %s "
                   "ORDER BY id DESC LIMIT 20", user["id"])
    return answer([{**r, "created": r["created"].isoformat()} for r in rows])


def download(request):
    user = who(request)
    row = user and db.one("""SELECT f.name, f.data FROM files f JOIN jobs j ON j.id = f.job_id
        WHERE f.id = %s AND j.user_id = %s AND f.side = 'out'""",
                          request.path_params["id"], user["id"])
    if not row:
        return problem("Not found.", 404)
    return Response(bytes(row["data"]), media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["name"])})


# ---------- money ----------

async def go_pay(request):
    """Go Premium. The message may say {"plan": "year"}; anything else means monthly."""
    try:
        data = await request.json()
    except ValueError:
        data = {}
    data = data if isinstance(data, dict) else {}
    plan = "year" if data.get("plan") == "year" else "month"
    return await run_in_threadpool(start_paying, request, plan, data.get("consent") is True)


def start_paying(request, plan, consent=False):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    if not pay.READY:
        return problem("Payments are not switched on yet.")
    if plan == "year" and not pay.YEAR_READY:
        return problem("The yearly plan is not switched on yet. Try monthly.")
    if user["plan"] == "pro":
        return answer({"url": pay.manage_page(user)})
    if not consent:
        return problem("Please accept the terms and the 14-day withdrawal notice first.")
    # in the first hours after sign up, Stripe gets the welcome discount
    track.note(user["id"], user["email"], "pay", f"{plan} · accepted terms and withdrawal notice")
    return answer({"url": pay.pay_page(user, intro=offer_left(user) > 0, plan=plan)})


def check_paid(request):
    """Back from Stripe: ask Stripe right now (no need to wait for the webhook)."""
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    if pay.READY and user["stripe_customer"]:
        pay.refresh_plan(user["stripe_customer"])
    plan = db.one("SELECT plan FROM users WHERE id = %s", user["id"])["plan"]
    if plan == "pro" and user["plan"] != "pro":
        track.note(user["id"], user["email"], "premium")
    return answer({"plan": plan})


async def stripe_says(request):
    body = await request.body()
    if not pay.READY or not pay.WEBHOOK_SECRET or not pay.really_from_stripe(body, request.headers.get(
            "stripe-signature", "")):
        return problem("Not from Stripe.")
    thing = (await request.json())["data"]["object"]
    if thing.get("customer"):
        await run_in_threadpool(pay.refresh_plan, thing["customer"])
    return answer({"ok": True})


def delete_me(request, data):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    kept, typed = user["password"], str(data.get("password", ""))[:200]
    right = secrets.compare_digest(scramble(typed, kept.split(":")[0]), kept)
    if not right and not (user["google"] and typed.strip().lower() == user["email"]):
        return problem("Wrong password." + (" Google members: write your email."
                                            if user["google"] else ""), 401)
    pay.stop_paying(user)                                  # first stop the payments
    db.do("DELETE FROM users WHERE id = %s", user["id"])   # jobs and files go too
    return answer({"ok": True})


# ---------- pages ----------

def home(request):
    return FileResponse(HERE / "page.html", headers={"Cache-Control": "no-cache"})


def legal(request):
    from extra import legal_page                  # fills in the "Last updated" date
    return legal_page("legal.html")


def health(request):
    db.one("SELECT 1 AS ok")
    return answer({"ok": True})


async def crashed(request, error):
    print("CRASH", request.url.path, repr(error), flush=True)
    return problem("Something broke on our side. Please try again.", 500)


routes = [
    Route("/", home), Route("/legal", legal), Route("/health", health),
    Route("/api/me", me), Route("/api/jobs", my_jobs),
    Route("/api/logout", logout, methods=["POST"]),
    Route("/api/jobs", new_job, methods=["POST"]),
    Route("/api/jobs/{id:int}", see_job), Route("/api/files/{id:int}", download),
    Route("/api/pay", go_pay, methods=["POST"]),
    Route("/api/check-paid", check_paid, methods=["POST"]),
    Route("/api/stripe", stripe_says, methods=["POST"]),
    Route("/api/delete-me", takes_json(delete_me), methods=["POST"]),
]
routes += auth.make_routes(scramble, let_in, too_often, takes_json, answer, problem)
routes += track.make_routes(who, takes_json, answer, problem)
routes += leads.make_routes(who, takes_json, answer, problem)
try:
    from extra import make_routes                          # some projects add more pages
    routes += make_routes(who, takes_json, answer, problem)
except ImportError:
    pass

db.setup()
auth.setup()
track.setup()
leads.setup()
app = Starlette(routes=routes, exception_handlers={Exception: crashed})
