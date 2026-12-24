"""auth.py - the door keeper: strong passwords, codes by email, forgotten passwords,
"3 wrong tries = make a new password", and "Continue with Google"."""
import hashlib
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode

import requests
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route

import db
import track

SITE = os.getenv("SITE_URL") or "http://localhost:8000"
GOOGLE_ID = os.getenv("GOOGLE_CLIENT_ID") or ""
GOOGLE_SECRET = os.getenv("GOOGLE_CLIENT_SECRET") or ""
GOOGLE_READY = bool(GOOGLE_ID and GOOGLE_SECRET)
SMTP_HOST = os.getenv("SMTP_HOST") or ""            # empty = no emails yet: log in with the password only
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER = os.getenv("SMTP_USER") or ""
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD") or ""
MAIL_FROM = os.getenv("MAIL_FROM") or SMTP_USER or "LumiLearn <no-reply@localhost>"
MAX_TRIES = 3                  # wrong passwords in a row before we ask for a new password
CODE_MINUTES = 10              # an email code works this long
EMAIL = r"[^@\s]+@[^@\s]+\.[^@\s]+"

TABLES = """
ALTER TABLE users ADD COLUMN IF NOT EXISTS failed int NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS google boolean NOT NULL DEFAULT false;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verified boolean NOT NULL DEFAULT true;
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS seen timestamptz NOT NULL DEFAULT now();
CREATE TABLE IF NOT EXISTS codes (
    ticket text PRIMARY KEY,
    user_id bigint REFERENCES users ON DELETE CASCADE,
    purpose text NOT NULL,
    code text NOT NULL,
    tries int NOT NULL DEFAULT 0,
    sent int NOT NULL DEFAULT 1,
    last_sent timestamptz NOT NULL DEFAULT now(),
    ends timestamptz NOT NULL);
"""

# the password rules. The page shows the same list with ticks.
RULES = [(r".{8,}", "at least 8 characters"), (r"[A-Z]", "one capital letter"),
         (r"[a-z]", "small letters"), (r"[0-9]", "one number"),
         (r"[^A-Za-z0-9]", "one symbol, like ! ? # @")]


def setup():
    """Add the new columns and the codes table (safe to run again and again)."""
    with db.pool.connection() as line:
        line.execute("SELECT pg_advisory_xact_lock(2)")
        for command in TABLES.split(";"):
            if command.strip():
                line.execute(command)


def weak(password):
    """None = good password. Otherwise: what is missing."""
    if len(password) > 200:
        return "This password is too long (200 characters at most)."
    missing = [text for rule, text in RULES if not re.search(rule, password)]
    return "Your password needs " + ", ".join(missing) + "." if missing else None


def short(text):
    return hashlib.sha256(text.encode()).hexdigest()


# ---------- email ----------

# Codes only travel by email. They are NEVER printed in the logs.
# Until SMTP is set up in .env, sign up and log in need only the password (no code).
# As soon as SMTP_HOST is filled in, the 6-number email code is asked again, by itself.
NO_MAIL = ("We can't send emails yet, so nobody can get a code right now. "
           "Please try again later.")
NOT_SENT = ("We could not send the code email just now. Please try again in a minute. "
            "If it keeps happening, write to us from the contact page.")


def can_get_mail(domain):
    """Is this a real email place? We ask the internet's phone book (DNS) if the part
    after @ can receive emails (it has an MX or an A record). Made-up places like
    "hello@nothing-here-123.com" are refused. If we cannot ask, we say yes: the email
    code is the real proof anyway."""
    import random
    import socket
    import struct
    try:
        resolver = "1.1.1.1"
        with open("/etc/resolv.conf") as conf:            # the phone book our server uses
            found = [l.split()[1] for l in conf if l.startswith("nameserver") and "." in l]
            resolver = found[0] if found else resolver
        name = b"".join(bytes([len(p)]) + p.encode("idna") for p in domain.split(".")) + b"\0"
        for kind in (15, 1):                              # 15 = MX (mail), 1 = A (address)
            number = random.randint(0, 65535)
            question = struct.pack(">HHHHHH", number, 0x0100, 1, 0, 0, 0) + name \
                + struct.pack(">HH", kind, 1)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as line:
                line.settimeout(3)
                line.sendto(question, (resolver, 53))
                reply = line.recv(4096)
            same, flags, _, answers = struct.unpack(">HHHH", reply[:8])
            if same != number:
                return True
            if flags & 0xF == 3:                          # "this place does not exist"
                return False
            if answers:
                return True
        return False                                      # it exists, but takes no mail
    except Exception:
        return True


def send_mail(to, subject, text, reply_to=None):
    """Send one email with the SMTP settings from .env. Never prints the email.
    Gives True when the email left, False when it did not."""
    if not SMTP_HOST:
        print("Email not sent: SMTP_HOST is empty in .env", flush=True)
        return False
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = MAIL_FROM, to, subject
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(text)
    try:
        if SMTP_PORT == 465:                       # some email companies use the "SSL" door
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20,
                                  context=ssl.create_default_context()) as server:
                if SMTP_USER:
                    server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(message)
            return True
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
            server.starttls(context=ssl.create_default_context())
            if SMTP_USER:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)
        return True
    except Exception as error:                     # say what broke, never the code itself
        print(f"Email not sent: {type(error).__name__}. Check the SMTP settings in .env",
              flush=True)
        return False


def mail_code(email, code, purpose):
    """Gives True when the code email left."""
    if purpose == "signup":
        return send_mail(email, f"Confirm your LumiLearn email: {code}",
                         f"Hi! Welcome to LumiLearn. Your code to confirm your email is: {code}\n\n"
                         f"It works for {CODE_MINUTES} minutes. If you did not make an account, "
                         "you can forget this email.\n\nLumi")
    if purpose == "login":
        return send_mail(email, f"Your LumiLearn code: {code}",
                         f"Hi! Your code to log in to LumiLearn is: {code}\n\n"
                         f"It works for {CODE_MINUTES} minutes. If this was not you, "
                         "please make a new password.\n\nLumi")
    return send_mail(email, f"Make a new LumiLearn password: {code}",
                     f"Hi! Your code to make a new password is: {code}\n\n"
                     f"It works for {CODE_MINUTES} minutes. If you did not ask for it, "
                     "you can forget this email.\n\nLumi")


# ---------- the 6-number codes ----------
# A "ticket" is a long secret the page keeps. The 6 numbers come by email.
# You need BOTH to come in.

def new_code(user_id, purpose, email):
    ticket, code = secrets.token_urlsafe(24), f"{secrets.randbelow(10**6):06d}"
    db.do("DELETE FROM codes WHERE ends < now() OR (user_id = %s AND purpose = %s)",
          user_id, purpose)
    db.do("INSERT INTO codes (ticket, user_id, purpose, code, ends) VALUES "
          "(%s, %s, %s, %s, now() + make_interval(mins => %s))",
          short(ticket), user_id, purpose, short(ticket + code), CODE_MINUTES)
    if user_id:                    # a stranger gets a ticket too, but no email
        if not mail_code(email, code, purpose):
            db.do("DELETE FROM codes WHERE ticket = %s", short(ticket))
            return None            # the email did not leave
    return ticket


def use_code(ticket, code, purpose):
    """Gives (user_id, None) when the code is right, or (None, "what went wrong").
    purpose can be one word, or a list of words ("signup" or "login")."""
    ticket, code = str(ticket)[:100], re.sub(r"\D", "", str(code))[:6]
    purposes = [purpose] if isinstance(purpose, str) else list(purpose)
    row = db.one("SELECT * FROM codes WHERE ticket = %s AND purpose = ANY(%s) AND ends > now()",
                 short(ticket), purposes)
    if not row:
        return None, "This code is too old. Press \"Send a new code\"."
    if row["tries"] >= 5:
        return None, "Too many wrong codes. Press \"Send a new code\"."
    if not row["user_id"] or not secrets.compare_digest(row["code"], short(ticket + code)):
        db.do("UPDATE codes SET tries = tries + 1 WHERE ticket = %s", short(ticket))
        return None, "This code is not right. Look at your email again."
    db.do("DELETE FROM codes WHERE ticket = %s", short(ticket))
    if row["purpose"] == "signup":                     # the email is real: remember it
        db.do("UPDATE users SET verified = true WHERE id = %s", row["user_id"])
    return row["user_id"], None


def make_routes(scramble, let_in, too_often, takes_json, answer, problem):
    """All the door routes. web.py gives us its helpers."""

    def code_sent(ticket, email, confirm=False):
        if not ticket:                                 # the email did not leave
            return problem(NOT_SENT, 503)
        return answer({"ticket": ticket, "email": email, "minutes": CODE_MINUTES,
                       "confirm": confirm})

    def must_reset(user):
        ticket = new_code(user["id"], "reset", user["email"])
        return JSONResponse({"error": f"You typed a wrong password {MAX_TRIES} times. "
                             "For your safety, please make a new password now. "
                             "We sent a code to your email.",
                             "must_reset": True, "ticket": ticket, "email": user["email"]},
                            403)

    def signup(request, data):
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not re.fullmatch(EMAIL, email) or len(email) > 200:
            return problem("Please write a real email address.")
        if weak(password):
            return problem(weak(password))
        if too_often("signup " + request.client.host,
                     int(os.getenv("SIGNUPS_PER_HOUR") or 10), 60):
            return problem("Too many new accounts from your place. Try again later.", 429)
        if not can_get_mail(email.split("@")[1]):
            return problem("This email address does not exist. Please check it for typos.")
        if not SMTP_HOST:                               # no email yet: come straight in
            row = db.one("INSERT INTO users (email, password, ask_profile) VALUES (%s, %s, true) "
                         "ON CONFLICT DO NOTHING RETURNING id", email, scramble(password))
            if not row:
                return problem("This email already has an account. Please log in.")
            track.note(row["id"], email, "signup")
            return let_in(row["id"])
        # the account waits ("not confirmed") until the code from the email is typed in.
        # Somebody who signed up but never confirmed can simply sign up again.
        row = db.one("INSERT INTO users (email, password, ask_profile, verified) "
                     "VALUES (%s, %s, true, false) ON CONFLICT (email) DO UPDATE "
                     "SET password = EXCLUDED.password WHERE users.verified = false "
                     "RETURNING id", email, scramble(password))
        if not row:
            return problem("This email already has an account. Please log in.")
        track.note(row["id"], email, "signup", "waiting for the email code")
        return code_sent(new_code(row["id"], "signup", email), email, True)   # check the email

    def login(request, data):
        email = str(data.get("email", "")).strip().lower()[:200]
        password = str(data.get("password", ""))[:200]
        if too_often("login " + email, 10, 15) or too_often("login " + request.client.host,
                                                            50, 15):
            return problem("Too many tries. Wait 15 minutes.", 429)
        user = db.one("SELECT * FROM users WHERE email = %s", email)
        kept = user["password"] if user else scramble("nobody")   # same speed for strangers
        same = secrets.compare_digest(scramble(password, kept.split(":")[0]), kept)
        if not user:
            return problem("Wrong email or password.", 401)
        if user["failed"] >= MAX_TRIES and SMTP_HOST:   # locked: a new password first (needs email)
            return must_reset(user)
        if not same and not SMTP_HOST:                  # no email yet: no lock, only the 15-min limit
            track.note(user["id"], email, "wrong-password")
            return problem("Wrong email or password.", 401)
        if not same:
            failed = db.one("UPDATE users SET failed = failed + 1 WHERE id = %s "
                            "RETURNING failed", user["id"])["failed"]
            track.note(user["id"], email, "wrong-password", f"try {failed} of {MAX_TRIES}")
            if failed >= MAX_TRIES:
                track.note(user["id"], email, "locked")
                return must_reset(user)
            left = MAX_TRIES - failed
            return problem(f"Wrong email or password. {left} "
                           f"{'try' if left == 1 else 'tries'} left.", 401)
        db.do("UPDATE users SET failed = 0 WHERE id = %s", user["id"])
        if not SMTP_HOST:                               # no email yet: the password is enough
            track.note(user["id"], email, "login", "password only (no email set up yet)")
            return let_in(user["id"])
        # every log in asks for a fresh code. Not confirmed yet? The code confirms the email too.
        purpose = "login" if user["verified"] else "signup"
        return code_sent(new_code(user["id"], purpose, email), email, purpose == "signup")

    def verify(request, data):
        user_id, trouble = use_code(data.get("ticket", ""), data.get("code", ""),
                                    ("login", "signup"))
        if trouble:
            return problem(trouble)
        track.note_user(user_id, "login", "with the email code")
        return let_in(user_id)

    def resend(request, data):
        """'Send a new code': same ticket, new 6 numbers. At most 3 times, 30 s apart."""
        if not SMTP_HOST:                           # no email = no code = no way in
            return problem(NO_MAIL, 503)
        ticket = short(str(data.get("ticket", ""))[:100])
        row = db.one("""SELECT c.*, u.email, now() - c.last_sent < interval '30 seconds' AS soon
                        FROM codes c JOIN users u ON u.id = c.user_id
                        WHERE c.ticket = %s AND c.ends > now()""", ticket)
        if not row:
            return answer({"ok": True})                 # strangers learn nothing
        if row["soon"] or row["sent"] > 3:
            return problem("Please wait a little before asking again.", 429)
        code = f"{secrets.randbelow(10**6):06d}"
        db.do("UPDATE codes SET code = %s, tries = 0, sent = sent + 1, last_sent = now(), "
              "ends = now() + make_interval(mins => %s) WHERE ticket = %s",
              short(str(data.get("ticket", ""))[:100] + code), CODE_MINUTES, ticket)
        if not mail_code(row["email"], code, row["purpose"]):
            return problem(NOT_SENT, 503)
        return answer({"ok": True})

    def forgot(request, data):
        if not SMTP_HOST:                           # no email = no code = no way in
            return problem(NO_MAIL, 503)
        email = str(data.get("email", "")).strip().lower()[:200]
        if not re.fullmatch(EMAIL, email):
            return problem("Please write a real email address.")
        if too_often("forgot " + email, 5, 60) or too_often("forgot " + request.client.host,
                                                            20, 60):
            return problem("Too many tries. Wait one hour.", 429)
        user = db.one("SELECT id FROM users WHERE email = %s", email)
        if user:
            track.note(user["id"], email, "forgot")
        # the same answer for everybody, so nobody can test which emails have an account
        return code_sent(new_code(user and user["id"], "reset", email), email)

    def reset(request, data):
        password = str(data.get("password", ""))
        if weak(password):
            return problem(weak(password))
        user_id, trouble = use_code(data.get("ticket", ""), data.get("code", ""), "reset")
        if trouble:
            return problem(trouble)
        user = db.one("UPDATE users SET password = %s, failed = 0, verified = true WHERE id = %s "
                      "RETURNING email", scramble(password), user_id)
        db.do("DELETE FROM sessions WHERE user_id = %s", user_id)   # log out everywhere
        track.note(user_id, user["email"], "new-password")
        send_mail(user["email"], "Your LumiLearn password was changed",
                  "Hi! Your password was just changed. If this was not you, "
                  "write to us from the contact page right away.\n\nLumi")
        return let_in(user_id)

    # ---------- Continue with Google ----------
    def google_start(request):
        if not GOOGLE_READY:
            return RedirectResponse("/", 302)
        state = secrets.token_urlsafe(24)
        reply = RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": GOOGLE_ID, "redirect_uri": SITE + "/auth/google/back",
            "response_type": "code", "scope": "openid email", "state": state,
            "prompt": "select_account"}), 302)
        reply.set_cookie("g_state", state, max_age=600, httponly=True,
                         secure=SITE.startswith("https"), samesite="lax")
        return reply

    def google_back(request):
        failed = RedirectResponse("/?login=failed", 302)
        state, kept = request.query_params.get("state", ""), request.cookies.get("g_state", "")
        code = request.query_params.get("code", "")
        if not GOOGLE_READY or not code or not kept or not secrets.compare_digest(state, kept):
            return failed
        token = requests.post("https://oauth2.googleapis.com/token", timeout=20, data={
            "code": code, "client_id": GOOGLE_ID, "client_secret": GOOGLE_SECRET,
            "redirect_uri": SITE + "/auth/google/back", "grant_type": "authorization_code"})
        if not token.ok:
            return failed
        info = requests.get("https://openidconnect.googleapis.com/v1/userinfo", timeout=20,
                            headers={"Authorization": "Bearer " + token.json()["access_token"]})
        if not info.ok or not info.json().get("email_verified"):
            return failed
        email = info.json()["email"].lower()[:200]
        row = db.one("INSERT INTO users (email, password, google, ask_profile) VALUES (%s, %s, true, true) "
                     "ON CONFLICT (email) DO UPDATE SET google = true, failed = 0, verified = true RETURNING id",
                     email, scramble(secrets.token_urlsafe(24)))
        track.note(row["id"], email, "google")
        reply = let_in(row["id"], RedirectResponse("/", 302))
        reply.delete_cookie("g_state")
        return reply

    return [Route("/api/signup", takes_json(signup), methods=["POST"]),
            Route("/api/login", takes_json(login), methods=["POST"]),
            Route("/api/verify", takes_json(verify), methods=["POST"]),
            Route("/api/resend", takes_json(resend), methods=["POST"]),
            Route("/api/forgot", takes_json(forgot), methods=["POST"]),
            Route("/api/reset", takes_json(reset), methods=["POST"]),
            Route("/auth/google", google_start), Route("/auth/google/back", google_back)]
