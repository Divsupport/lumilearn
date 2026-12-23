"""admin.py - small tools for you, the boss.
Run on the server:  docker compose exec web uv run --no-sync python admin.py stats"""
import secrets
import sys

import db

what = sys.argv[1] if len(sys.argv) > 1 else "stats"
if what == "stats":
    row = db.one("""SELECT (SELECT count(*) FROM users) AS members,
        (SELECT count(*) FROM users WHERE plan = 'pro') AS paying,
        (SELECT count(*) FROM jobs WHERE created > now() - interval '1 day') AS jobs_today,
        (SELECT count(*) FROM jobs WHERE status = 'waiting') AS waiting,
        (SELECT count(*) FROM jobs WHERE status = 'failed'
         AND created > now() - interval '1 day') AS failed_today""")
    for name, number in row.items():
        print(f"{name:14} {number}")
elif what == "password" and len(sys.argv) > 2:       # somebody forgot the password
    from web import scramble
    new = secrets.token_urlsafe(9)
    changed = db.do("UPDATE users SET password = %s WHERE email = %s",
                    scramble(new), sys.argv[2].lower())
    db.do("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = %s)",
          sys.argv[2].lower())
    print("New password: " + new if changed else "Nobody has this email.")
elif what == "forget-test-payments":                  # once, when you switch to real money
    n = db.do("UPDATE users SET plan = 'free', stripe_customer = NULL")
    print(f"{n} members are on the free plan again. Test payments are forgotten.")
else:
    print("Use:  admin.py stats\n      admin.py password someone@example.com\n"
          "      admin.py forget-test-payments")
