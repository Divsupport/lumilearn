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
elif what in ("leads", "leads-csv"):                # the "About you" answers of new members
    import csv
    import leads
    rows = db.many(f"""SELECT u.email, u.plan, {", ".join("p." + f for f in leads.FIELDS)},
                       p.created FROM profiles p JOIN users u ON u.id = p.user_id
                       ORDER BY p.created DESC""")
    if what == "leads-csv":                          # a file for Excel or Google Sheets
        out = csv.writer(sys.stdout)
        out.writerow(["email", "plan"] + leads.FIELDS + ["created"])
        for r in rows:
            out.writerow([r["email"], r["plan"]] + [r[f] for f in leads.FIELDS]
                         + [f'{r["created"]:%Y-%m-%d %H:%M}'])
    else:
        print(f"{len(rows)} leads")
        for r in rows:
            print(f'\n{r["created"]:%d %b %Y}  {r["full_name"]} <{r["email"]}>  {r["plan"]}')
            print(f'  {r["age_range"]} · {r["gender"]} · lives in {r["country"]} · born in '
                  f'{r["birth_country"]} · origin {r["origin_country"]} · speaks {r["language"]}')
            print(f'  {r["occupation"]} · {r["level"]} · {r["subject"]}')
            print(f'  here to: {r["reason"]} · found us: {r["heard_from"]} · goal: {r["daily_goal"]}'
                  f' · emails OK: {"yes" if r["news_ok"] else "no"}')
elif what == "cleanups":                             # when old data was deleted (after 7 days)
    for r in db.many("SELECT at, detail FROM activity WHERE action = 'cleanup' "
                     "ORDER BY at DESC LIMIT 30"):
        print(f'{r["at"]:%d %b %Y %H:%M}  {r["detail"]}')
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
elif what == "costs":                                # AI tokens and money (costs.py)
    import costs
    days = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 30
    r = costs.report(days)
    t = r["total"]
    print(f"AI usage, last {days} days")
    if not t["calls"]:
        print("No AI calls recorded yet.")
        sys.exit()
    print(f"  calls            {t['calls']}  ({t['failed']} failed)")
    print(f"  tokens in / out  {t['tokens_in']:,} / {t['tokens_out']:,}")
    print(f"  REAL cost        {costs.money(t['reported'])}  (reported by the AI company, "
          f"{t['with_reported']} of {t['calls']} calls)")
    print(f"  ESTIMATED cost   {costs.money(t['estimated'])}  (tokens x our price table, "
          f"{t['with_estimated']} of {t['calls']} calls)")
    print(f"  best guess total {costs.money(t['best'])}  (real cost when we have it, else the estimate)")
    print("\nPer feature (one job = one tutor answer, or one whole quiz):")
    for f in r["by_feature"]:
        print(f"  {f['feature']:8} {f['jobs']:5} jobs  {f['calls']:6} calls  {f['tokens'] or 0:>10,} tokens"
              f"  total {costs.money(f['cost'])}  per job {costs.money(f['per_job'])}"
              f"  median {int(f['ms_median'] or 0)} ms per call")
    print("\nPer model:")
    for m in r["by_model"]:
        print(f"  {m['model']:40} {m['calls']:6} calls  in {m['tokens_in'] or 0:,}  out {m['tokens_out'] or 0:,}"
              f"  real {costs.money(m['reported'])}  estimated {costs.money(m['estimated'])}")
    print("\nPer day:")
    for d in r["by_day"]:
        print(f"  {d['day']}  {d['calls']:6} calls  {d['tokens'] or 0:>10,} tokens  {costs.money(d['cost'])}")
    print("\nPer month:")
    for m in r["by_month"]:
        print(f"  {m['month']}  {m['calls']:6} calls  {m['tokens'] or 0:>10,} tokens  {costs.money(m['cost'])}")
    print("\nTop members by cost (only you can see this):")
    for u in r["by_user"]:
        print(f"  {u['who']:35} {u['plan'] or '-':5} {u['calls']:6} calls  {costs.money(u['cost'])}")
    if r["no_price"]:
        print("\nNo price for: " + ", ".join(r["no_price"])
              + "\n  Fix:  admin.py fetch-prices   or   admin.py set-price MODEL IN OUT")
elif what == "prices":                               # the price table for estimates
    rows = db.many("SELECT * FROM ai_prices ORDER BY model")
    if not rows:
        print("The price table is empty. Run:  admin.py fetch-prices")
    for p in rows:
        print(f"{p['model']:40} in ${float(p['usd_in_per_million']):.4f}  out "
              f"${float(p['usd_out_per_million']):.4f} per 1M tokens  ({p['source']}, "
              f"{p['updated']:%d %b %Y})")
elif what == "set-price" and len(sys.argv) > 4:      # admin.py set-price MODEL 0.10 0.40
    import costs
    costs.set_price(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))
    print(f"Saved: {sys.argv[2]} costs ${sys.argv[3]} in / ${sys.argv[4]} out per 1M tokens.")
elif what == "fetch-prices":                         # today's prices from OpenRouter
    import ai
    import costs
    used = {r["model"] for r in db.many("SELECT DISTINCT model FROM ai_usage")} | {ai.MODEL}
    found = costs.fetch_prices(used)
    for model, (usd_in, usd_out) in found.items():
        print(f"{model:40} in ${usd_in:.4f}  out ${usd_out:.4f} per 1M tokens")
    for model in sorted(used - set(found)):
        print(f"{model:40} not on OpenRouter (local model = free, or type it: admin.py set-price)")
elif what == "forget-test-payments":                  # once, when you switch to real money
    n = db.do("UPDATE users SET plan = 'free', stripe_customer = NULL")
    print(f"{n} members are on the free plan again. Test payments are forgotten.")
else:
    print("Use:  admin.py stats\n      admin.py password someone@example.com\n"
          "      admin.py messages\n      admin.py people\n"
          "      admin.py history someone@example.com\n      admin.py crowd 100\n"
          "      admin.py crowd-clean\n      admin.py forget-test-payments\n"
          "      admin.py costs [days]\n      admin.py prices\n      admin.py fetch-prices\n"
          "      admin.py set-price MODEL USD_IN USD_OUT   (per 1 million tokens)")
