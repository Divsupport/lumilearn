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
    changed = db.do("UPDATE users SET password = %s, failed = 0 WHERE email = %s",
                    scramble(new), sys.argv[2].lower())
    db.do("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = %s)",
          sys.argv[2].lower())
    print("New password: " + new if changed else "Nobody has this email.")
elif what == "messages":                             # read the contact form messages
    for m in db.many("SELECT * FROM messages ORDER BY id DESC LIMIT 20"):
        print(f'\n#{m["id"]}  {m["created"]:%d %b %Y %H:%M}  {m["topic"]}')
        print(f'From: {m["name"]} <{m["email"]}>')
        print(m["text"])
elif what == "people":                               # every member, and what they did last
    for u in db.many("SELECT email, plan, created, last_action, last_seen, last_input "
                     "FROM users ORDER BY last_seen DESC NULLS LAST LIMIT 100"):
        seen = u["last_seen"] and f'{u["last_seen"]:%d %b %H:%M}' or "never"
        print(f'{u["email"]:35} {u["plan"]:5} last: {seen:12} {u["last_action"] or "-"}')
        if u["last_input"]:
            print(f'{"":35} last input: {u["last_input"][:80]}')
elif what == "history" and len(sys.argv) > 2:       # the diary of one member
    import track
    rows = db.many("SELECT * FROM activity WHERE email = %s ORDER BY at DESC LIMIT 50",
                   sys.argv[2].lower())
    if not rows:
        print("Nothing written for this email.")
    for r in reversed(rows):
        words = track.WORDS.get(r["action"], r["action"])
        print(f'{r["at"]:%d %b %Y %H:%M}  {words}' + (f': {r["detail"]}' if r["detail"] else ""))
elif what == "crowd" and len(sys.argv) > 2:         # for crowd.py: test members, already logged in
    from web import short
    for _ in range(min(int(sys.argv[2]), 1000)):
        email = f"crowd-{secrets.token_hex(6)}@example.test"
        user = db.one("INSERT INTO users (email, password) VALUES (%s, 'no-login') RETURNING id", email)
        token = secrets.token_urlsafe(32)
        db.do("INSERT INTO sessions (token, user_id, ends) VALUES (%s, %s, now() + interval '1 day')",
              short(token), user["id"])
        print("TOKEN", token)
elif what == "crowd-clean":                          # after the crowd test: delete the test members
    n = db.do("DELETE FROM users WHERE email LIKE 'crowd-%%@example.test'")
    print(f"{n} test members deleted (with their jobs and diary).")
elif what == "forget-test-payments":                  # once, when you switch to real money
    n = db.do("UPDATE users SET plan = 'free', stripe_customer = NULL")
    print(f"{n} members are on the free plan again. Test payments are forgotten.")
else:
    print("Use:  admin.py stats\n      admin.py password someone@example.com\n"
          "      admin.py messages\n      admin.py people\n"
          "      admin.py history someone@example.com\n      admin.py crowd 100\n"
          "      admin.py crowd-clean\n      admin.py forget-test-payments")
