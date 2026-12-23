"""track.py - Lumi's diary and the ad corner.

1. The diary: every member (by email) gets a line for each thing they do:
   signed up, logged in, uploaded a course, asked a question, finished a quiz...
   We also keep their LAST input (last question or last file), so the app remembers them.
   Read it with:  admin.py history someone@example.com
2. The ad corner: free members who used their free uploads or questions can watch ads:
   3 ads = 1 extra upload, 3 ads = 1 extra question to Lumi.
3. The 24-hour clock: when a free member uses their last upload (or question),
   a 24-hour countdown starts right then. At zero, they get a fresh set.
"""
import os
import secrets

from starlette.routing import Route

import db

ADS_PER_UPLOAD = int(os.getenv("ADS_PER_UPLOAD") or 3)            # 3 ads = 1 extra upload
AD_UPLOADS_PER_DAY = int(os.getenv("AD_UPLOADS_PER_DAY") or 2)     # at most 2 such uploads a day
ADS_PER_QUESTION = int(os.getenv("ADS_PER_QUESTION") or 3)        # 3 ads = 1 extra question
AD_QUESTIONS_PER_DAY = int(os.getenv("AD_QUESTIONS_PER_DAY") or 5) # at most 5 such questions a day
AD_SECONDS = int(os.getenv("AD_SECONDS") or 15)                   # how long one ad lasts
WAIT_HOURS = int(os.getenv("WAIT_HOURS") or 24)                   # the wait after the last free one
ACTION = {"upload": "quiz", "question": "ask"}                    # prize name -> job name
# for each prize: how many ads it costs, and how many you can win in one day
PRIZES = {"upload": (ADS_PER_UPLOAD, AD_UPLOADS_PER_DAY),
          "question": (ADS_PER_QUESTION, AD_QUESTIONS_PER_DAY)}

TABLES = """
CREATE TABLE IF NOT EXISTS activity (
    id bigserial PRIMARY KEY,
    user_id bigint REFERENCES users ON DELETE CASCADE,
    email text NOT NULL,
    action text NOT NULL,
    detail text NOT NULL DEFAULT '',
    at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS activity_user ON activity (user_id, at);
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_input text;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_action text;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_seen timestamptz;
CREATE TABLE IF NOT EXISTS ads (
    token text PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    started timestamptz NOT NULL DEFAULT now(),
    done boolean NOT NULL DEFAULT false);
CREATE INDEX IF NOT EXISTS ads_user ON ads (user_id, started);
ALTER TABLE ads ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'upload';
CREATE TABLE IF NOT EXISTS limits (
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    action text NOT NULL,
    since timestamptz NOT NULL DEFAULT date_trunc('day', now()),
    until timestamptz,
    PRIMARY KEY (user_id, action));
"""

# the words people see for each diary line
WORDS = {"signup": "made an account", "login": "logged in", "google": "logged in with Google",
         "wrong-password": "typed a wrong password", "locked": "was locked after 3 wrong passwords",
         "forgot": "asked for a new password", "new-password": "made a new password",
         "logout": "logged out", "upload": "uploaded a course", "question": "asked Lumi",
         "score": "finished a quiz", "pay": "opened the payment page", "premium": "became Premium",
         "contact": "wrote to us", "ad": "watched an ad", "ad-upload": "won an extra upload with ads",
         "ad-question": "won an extra question with an ad", "profile": "filled in 'About you'",
         "cleanup": "cleaned old data"}


def setup():
    with db.pool.connection() as line:
        line.execute(TABLES)


def note(user_id, email, action, detail="", last_input=None):
    """Write one diary line. Never breaks the app, even if the diary has a problem."""
    try:
        detail = str(detail or "")[:300]
        db.do("INSERT INTO activity (user_id, email, action, detail) VALUES (%s, %s, %s, %s)",
              user_id, email or "?", action, detail)
        if user_id:
            db.do("UPDATE users SET last_action = %s, last_seen = now(), "
                  "last_input = coalesce(%s, last_input) WHERE id = %s",
                  action, last_input and str(last_input)[:500], user_id)
    except Exception as error:                      # the diary must never stop a login
        print("DIARY PROBLEM", repr(error))


def note_user(user_id, action, detail="", last_input=None):
    """The same, when we only know the member's number."""
    row = db.one("SELECT email FROM users WHERE id = %s", user_id) if user_id else None
    note(user_id, row and row["email"], action, detail, last_input)


def remember(user):
    """What the app knows about this member, for the 'Welcome back' line."""
    row = db.one("SELECT u.last_input, a.action, a.at FROM users u JOIN activity a ON a.user_id = u.id "
                 "AND a.action IN ('question', 'upload') WHERE u.id = %s ORDER BY a.at DESC LIMIT 1",
                 user["id"])
    if not row or not row["last_input"]:
        return None
    return {"input": row["last_input"], "action": row["action"],
            "words": WORDS[row["action"]], "when": row["at"].isoformat()}


# ---------- the ad corner ----------

def window(line, user_id, action):
    """The member's free set of uploads ('quiz') or questions ('ask').
    since = when this set started. until = when the 24-hour wait ends (None = not waiting).
    When the wait is over, a fresh set starts by itself."""
    line.execute("INSERT INTO limits (user_id, action) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                 (user_id, action))
    row = line.execute("UPDATE limits SET since = until, until = NULL WHERE user_id = %s "
                       "AND action = %s AND until <= now() RETURNING since, until",
                       (user_id, action)).fetchone()
    if not row:
        row = line.execute("SELECT since, until FROM limits WHERE user_id = %s AND action = %s",
                           (user_id, action)).fetchone()
    return row["since"], row["until"]


def start_wait(line, user_id, action):
    """All used up: start the 24-hour clock now (or keep the one already running).
    Gives back how many seconds are left."""
    return line.execute("UPDATE limits SET until = coalesce(until, now() + make_interval(hours => %s)) "
                        "WHERE user_id = %s AND action = %s "
                        "RETURNING greatest(0, ceil(extract(epoch FROM until - now())))::int AS s",
                        (WAIT_HOURS, user_id, action)).fetchone()["s"]


def ads_today(line, user_id, kind="upload"):
    """How many ads (for this prize) the member finished in this set, and how many prizes that won."""
    need, most = PRIZES[kind]
    since = window(line, user_id, ACTION[kind])[0]
    done = line.execute("SELECT count(*) AS n FROM ads WHERE user_id = %s AND kind = %s AND done "
                        "AND started >= %s", (user_id, kind, since)).fetchone()["n"]
    return done, min(most, done // need)


def ads_info(line, user_id, kind="upload"):
    need, most = PRIZES[kind]
    done, won = ads_today(line, user_id, kind)
    return {"kind": kind, "watched": done % need if won < most else 0, "needed": need,
            "seconds": AD_SECONDS, "won_today": won, "can_win": won < most}


def make_routes(who, takes_json, answer, problem):

    def ad_start(request, data):
        """'Start the ad': we write down WHEN it started, so nobody can skip it."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        if user["plan"] == "pro":
            return problem("Premium members have no limits. No ads for you!")
        kind = data.get("kind", "upload")
        if kind not in PRIZES:
            return problem("I do not know this prize.")
        with db.pool.connection() as line:
            if not ads_info(line, user["id"], kind)["can_win"]:
                return problem(f"You already won {PRIZES[kind][1]} extra {kind}s with ads "
                               "today. Come back tomorrow!", 429)
            token = secrets.token_urlsafe(18)
            line.execute("INSERT INTO ads (token, user_id, kind) VALUES (%s, %s, %s)",
                         (token, user["id"], kind))
        return answer({"token": token, "seconds": AD_SECONDS})

    def ad_done(request, data):
        """'The ad is finished': only counts if the whole ad time really passed."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        with db.pool.connection() as line:
            line.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user["id"],))
            row = line.execute("SELECT kind, now() - started >= make_interval(secs => %s) AS long_enough "
                               "FROM ads WHERE token = %s AND user_id = %s AND NOT done",
                               (AD_SECONDS - 1, str(data.get("token", ""))[:60],
                                user["id"])).fetchone()
            if not row:
                return problem("This ad was already counted.")
            if not row["long_enough"]:
                return problem("Please watch the whole ad.")
            kind = row["kind"]
            before = ads_today(line, user["id"], kind)[1]
            line.execute("UPDATE ads SET done = true WHERE token = %s",
                         (str(data.get("token", ""))[:60],))
            info = ads_info(line, user["id"], kind)
        won = info["won_today"] > before
        note(user["id"], user["email"], "ad-" + kind if won else "ad", "" if won else "for " + kind)
        return answer({**info, "won": won})

    return [Route("/api/ads/start", takes_json(ad_start), methods=["POST"]),
            Route("/api/ads/done", takes_json(ad_done), methods=["POST"])]
