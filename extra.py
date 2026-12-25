"""extra.py - things only LumiLearn needs: courses, quiz cards, scores, contact messages,
and the other pages of the site (pricing, FAQ, about, contact)."""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from starlette.responses import FileResponse, HTMLResponse, Response
from starlette.routing import Route

import library
from boxes import next_box, next_day

HERE = Path(__file__).parent

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def legal_date(today=None):
    """The "Last updated" date of the legal pages: the most recent 15th of a month (Paris time).
    It moves forward by itself every month on the 15th, with nothing to run and nothing to store."""
    if today is None:
        try:
            from zoneinfo import ZoneInfo
            today = datetime.now(ZoneInfo("Europe/Paris")).date()
        except Exception:                         # no time-zone data on this machine
            today = datetime.now(timezone.utc).date()
    if today.day < 15:
        today = today.replace(day=1) - timedelta(days=1)    # before the 15th: last month
    return today.replace(day=15)


def legal_page(path):
    """A legal page with its "Last updated" date filled in, e.g. 15 December 2026."""
    day = legal_date()
    shown = f'<time datetime="{day.isoformat()}">{day.day} {MONTHS[day.month - 1]} {day.year}</time>'
    text = (HERE / path).read_text(encoding="utf-8").replace("{{LEGAL_UPDATED}}", shown)
    return HTMLResponse(text, headers={"Cache-Control": "no-cache"})
PAGES = {"pricing": "pricing.html", "contact": "contact.html", "faq": "faq.html",
         "about": "about.html"}
PAGES.update({name: f"legal/{name}.html" for name in (
    "terms", "privacy", "cookies", "refunds", "subscriptions", "acceptable-use", "ai-disclaimer")})

TABLES = """
CREATE TABLE IF NOT EXISTS courses (
    user_id bigint PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    pieces jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS cards (
    id bigserial PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    topic text NOT NULL,
    question text NOT NULL,
    data jsonb NOT NULL,
    box int NOT NULL DEFAULT 1,
    due date NOT NULL DEFAULT current_date,
    asked int NOT NULL DEFAULT 0,
    correct int NOT NULL DEFAULT 0,
    UNIQUE (user_id, question));
CREATE INDEX IF NOT EXISTS cards_due ON cards (user_id, due);
CREATE TABLE IF NOT EXISTS scores (
    id bigserial PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    right_ones int NOT NULL,
    total int NOT NULL,
    created timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS scores_user ON scores (user_id, created);
ALTER TABLE scores ADD COLUMN IF NOT EXISTS quiz_id bigint;
CREATE UNIQUE INDEX IF NOT EXISTS scores_one_per_quiz ON scores (user_id, quiz_id);
CREATE TABLE IF NOT EXISTS answers (
    id bigserial PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    quiz_id bigint,
    card_id bigint,
    question text NOT NULL,
    chosen text NOT NULL,
    answer text NOT NULL,
    right_one boolean NOT NULL,
    at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS answers_quiz ON answers (user_id, quiz_id);
CREATE INDEX IF NOT EXISTS answers_at ON answers (at);
CREATE TABLE IF NOT EXISTS messages (
    id bigserial PRIMARY KEY,
    user_id bigint REFERENCES users ON DELETE SET NULL,
    name text NOT NULL,
    email text NOT NULL,
    topic text NOT NULL,
    text text NOT NULL,
    created timestamptz NOT NULL DEFAULT now());
"""
TABLES += ";\n" + library.TABLES        # the documents shelf (after courses: it moves old courses in)


def make_routes(who, takes_json, answer, problem):
    import db
    import track

    def practice_day(me):
        """The member's practice 'today'. While their 24-hour countdown runs, the day stays
        the same. When the countdown ends, a new practice day starts (and new cards come back).
        Members who never run out: a normal day."""
        row = db.one("SELECT (min(until) - make_interval(hours => %s))::date AS day FROM limits "
                     "WHERE user_id = %s AND until > now()", track.WAIT_HOURS, me)
        return (row and row["day"]) or db.one("SELECT current_date AS day")["day"]

    def see_card(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        day = practice_day(me)
        wanted = request.query_params.get("id", "")
        if wanted.isdigit():                       # one card of a quiz you are playing
            card = db.one("SELECT id, data FROM cards WHERE id = %s AND user_id = %s "
                          "AND due <= %s", int(wanted), me, day)
        else:                                      # the next card Lumi picked for today
            card = db.one("SELECT id, data FROM cards WHERE user_id = %s "
                          "AND due <= %s ORDER BY due, box, id LIMIT 1", me, day)
        due = db.one("SELECT count(*) AS n FROM cards WHERE user_id = %s "
                     "AND due <= %s", me, day)["n"]
        topics = db.many("SELECT topic, sum(correct) * 100 / sum(asked) AS score FROM cards "
                         "WHERE user_id = %s AND asked > 0 GROUP BY topic ORDER BY 2", me)
        topics = [{"topic": t["topic"], "score": int(t["score"])} for t in topics]
        weak = [t["topic"] for t in topics if t["score"] < 70][:2]
        plan = (f"Questions to answer today: {due}." if due
                else "Nothing to answer. Make a new quiz, or come back tomorrow.")
        if weak:
            plan += " Read again: " + " and ".join(weak) + "."
        # when do the next cards come back? (for the "all done" message)
        later = db.one("SELECT min(due) - %s AS days, count(*) AS n FROM cards "
                       "WHERE user_id = %s AND due > %s", day, me, day)
        # we do NOT send the right answer, or people could peek
        return answer({"plan": plan, "topics": topics, "due": due,
                       "next_in_days": later["days"], "later": later["n"], "card": card and {
            "id": card["id"], "question": card["data"]["question"],
            "options": card["data"]["options"]}})

    def answer_card(request, data):
        user = who(request)
        day = user and practice_day(user["id"])
        card = user and db.one("SELECT * FROM cards WHERE id = %s AND user_id = %s "
                               "AND due <= %s", int(data.get("id") or 0), user["id"], day)
        if not card:
            return problem("This card is not for today.", 404)
        q = card["data"]
        good = q["options"][q["right_option"]]
        right = data.get("choice") == good
        box = next_box(card["box"], right)
        changed = db.do("UPDATE cards SET box = %s, due = %s, asked = asked + 1, "
                        "correct = correct + %s WHERE id = %s AND due = %s",
                        box, next_day(box, day), int(right), card["id"], card["due"])
        quiz = str(data.get("quiz") or "")              # which quiz (upload) this answer is for
        quiz = int(quiz) if quiz.isdigit() else None
        if changed:                                     # only once, even after a double click
            db.do("INSERT INTO answers (user_id, quiz_id, card_id, question, chosen, answer, "
                  "right_one) VALUES (%s, %s, %s, %s, %s, %s, %s)", user["id"], quiz, card["id"],
                  q["question"], str(data.get("choice"))[:500], good, right)
        return answer({"right": right, "answer": good, "explanation": q["explanation"],
                       "quote": q["quote"], "page": q["page"],
                       "where": q.get("where") or f'page {q["page"]}'})

    def percent(right, total):
        return round(right * 100 / total) if total else 0

    def save_score(request, data):
        """At the end of a quiz: the SERVER counts the right and wrong answers it saved."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        quiz = str(data.get("quiz") or "")
        if quiz.isdigit():                              # a new quiz: count the saved answers
            row = db.one("SELECT count(*) AS total, count(*) FILTER (WHERE right_one) AS right "
                         "FROM answers WHERE user_id = %s AND quiz_id = %s", me, int(quiz))
            right, total, quiz = row["right"], row["total"], int(quiz)
        else:                                           # an old quiz started before this update
            try:
                right, total, quiz = int(data.get("right")), int(data.get("total")), None
            except (TypeError, ValueError):
                return problem("I could not read this score.")
        if not 0 <= right <= total <= 200 or total == 0:
            return problem("I could not read this score.")
        before = db.one("SELECT right_ones, total FROM scores WHERE user_id = %s "
                        "AND quiz_id IS DISTINCT FROM %s ORDER BY id DESC LIMIT 1", me, quiz)
        new = db.do("INSERT INTO scores (user_id, right_ones, total, quiz_id) VALUES "
                    "(%s, %s, %s, %s) ON CONFLICT DO NOTHING", me, right, total, quiz)
        if new:
            import track
            track.note(me, user["email"], "score", f"{right} right, {total - right} wrong")
        now = percent(right, total)
        last = before and percent(before["right_ones"], before["total"])
        return answer({"right": right, "wrong": total - right, "total": total, "percent": now,
                       "previous": last, "change": None if before is None else now - last})

    def stats(request):
        """The numbers for "Your progress"."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        row = db.one("""SELECT count(*) AS cards, count(*) FILTER (WHERE box = 4) AS mastered,
            coalesce(sum(asked), 0) AS asked, coalesce(sum(correct), 0) AS correct
            FROM cards WHERE user_id = %s""", me)
        last = db.many("""SELECT s.quiz_id, s.right_ones, s.total, s.created,
            EXISTS (SELECT 1 FROM answers a WHERE a.user_id = s.user_id
                    AND a.quiz_id = s.quiz_id) AS kept
            FROM scores s WHERE s.user_id = %s ORDER BY s.id DESC LIMIT 7""", me)
        quizzes = db.one("SELECT count(*) AS n FROM scores WHERE user_id = %s", me)["n"]
        shown = [{"quiz": s["quiz_id"], "right": s["right_ones"], "total": s["total"],
                  "wrong": s["total"] - s["right_ones"],
                  "percent": percent(s["right_ones"], s["total"]), "kept": s["kept"],
                  "day": s["created"].strftime("%d %b")} for s in last]
        latest = shown[0] if shown else None
        before = shown[1:]
        return answer({
            "cards": row["cards"], "mastered": row["mastered"], "quizzes": quizzes,
            "accuracy": round(row["correct"] * 100 / row["asked"]) if row["asked"] else None,
            "latest": latest,
            "previous": before[0]["percent"] if before else None,
            "average_before": round(sum(b["percent"] for b in before) / len(before)) if before else None,
            "last": list(reversed(shown))})

    def quiz_answers(request):
        """The questions and your answers of one past quiz (kept 7 days)."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        rows = db.many("SELECT question, chosen, answer, right_one FROM answers "
                       "WHERE user_id = %s AND quiz_id = %s ORDER BY id",
                       user["id"], request.path_params["id"])
        return answer({"answers": [{"question": r["question"], "chosen": r["chosen"],
                                    "answer": r["answer"], "right": r["right_one"]} for r in rows]})

    def contact(request, data):
        """The contact form. We keep the message so you can read it with admin.py."""
        name = str(data.get("name", "")).strip()[:100]
        email = str(data.get("email", "")).strip().lower()[:200]
        topic = str(data.get("topic", "")).strip()[:60] or "Something else"
        text = str(data.get("text", "")).strip()[:4000]
        if data.get("website"):                    # a hidden box only robots fill in
            return answer({"ok": True})
        if not name:
            return problem("Please write your name.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return problem("Please write a real email address.")
        if len(text) < 10:
            return problem("Please write a little more (10 letters or more).")
        key = "contact " + request.client.host
        db.do("INSERT INTO hits (who) VALUES (%s)", key)
        if db.one("SELECT count(*) AS n FROM hits WHERE who = %s "
                  "AND at > now() - interval '1 hour'", key)["n"] > 5:
            return problem("You sent many messages. Please wait one hour.", 429)
        user = who(request)
        db.do("INSERT INTO messages (user_id, name, email, topic, text) "
              "VALUES (%s, %s, %s, %s, %s)", user and user["id"], name, email, topic, text)
        owner = os.getenv("OWNER_EMAIL") or ""         # YOUR inbox: every message comes to you
        if owner:
            import threading

            import auth
            account = f"{user['email']} ({user['plan']})" if user else "not logged in"
            threading.Thread(target=auth.send_mail, daemon=True, args=(
                owner, f"LumiLearn message: {topic} from {name}",
                f"Name: {name}\nEmail: {email}\nAccount: {account}\nTopic: {topic}\n\n{text}\n\n"
                "Press Reply to answer this person.", email)).start()
        if user:
            import track
            track.note(user["id"], user["email"], "contact", topic)
        return answer({"ok": True})

    # ---------- the documents shelf (library.py) ----------
    def documents(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        return answer({"documents": [{"id": d["id"], "name": d["name"], "kind": d["kind"],
                                      "pieces": d["pieces"], "can_open": d["can_open"],
                                      "added": d["created"].isoformat()}
                                     for d in library.shelf(user["id"])],
                       "max": library.MAX_DOCS})

    def current_course(request):
        """The course on the Upload card: the last quiz you made since you logged in.
        It stays (also after a refresh, on any device) until all its questions are answered.
        Logging out clears the card; your documents stay on the shelf."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        job = db.one("""SELECT id, result, created FROM jobs WHERE user_id = %s AND action = 'quiz'
            AND status = 'done' AND created > coalesce((SELECT max(at) FROM activity
            WHERE user_id = %s AND action = 'logout'), '-infinity') ORDER BY id DESC LIMIT 1""",
                     user["id"], user["id"])
        rounds = [b for b in ((job and job["result"] or {}).get("blocks") or []) if b.get("type") == "round"]
        if not rounds or not rounds[0].get("ids"):
            return answer({"course": None})
        ids = [int(i) for i in rounds[0]["ids"]]
        done = {r["card_id"] for r in db.many("SELECT DISTINCT card_id FROM answers WHERE user_id = %s "
                                               "AND quiz_id = %s", user["id"], job["id"])}
        left = [i for i in ids if i not in done]
        if not left:                                   # every question answered: the card is free again
            return answer({"course": None})
        return answer({"course": {"quiz": job["id"], "name": rounds[0].get("doc") or "your last course",
                                  "made": len(ids), "answered": len(ids) - len(left), "left": left,
                                  "uploaded": job["created"].isoformat()}})

    def delete_document(request, data):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        if not library.remove(user["id"], request.path_params["id"]):
            return problem("Not found.", 404)
        return answer({"ok": True})

    def document_file(request):
        """Open the cited PDF in the browser. Only the owner, only while we keep it."""
        from urllib.parse import quote
        user = who(request)
        row = user and library.original(user["id"], request.path_params["id"])
        if not row:
            return problem("This file is not kept any more (we keep uploads 7 days). "
                           "The passage is still shown in Lumi's answer.", 404)
        return Response(bytes(row["data"]), media_type="application/pdf", headers={
            "Content-Disposition": "inline; filename*=UTF-8''" + quote(row["name"]),
            "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})

    # GDPR access and portability: everything we hold about you, as one JSON file.
    # Left out on purpose: the password hash, login codes, session and ad tokens, file bytes.
    MY_DATA = {
        "profile": "SELECT * FROM profiles WHERE user_id = %s",
        "documents": "SELECT id, name, kind, pieces, created FROM documents WHERE user_id = %s",
        "jobs": "SELECT id, action, inputs, status, result, error, created, finished "
                "FROM jobs WHERE user_id = %s ORDER BY id",
        "practice_cards": "SELECT * FROM cards WHERE user_id = %s ORDER BY id",
        "quiz_answers": "SELECT * FROM answers WHERE user_id = %s ORDER BY id",
        "scores": "SELECT * FROM scores WHERE user_id = %s ORDER BY id",
        "activity": "SELECT action, detail, at FROM activity WHERE user_id = %s ORDER BY id",
        "contact_messages": "SELECT * FROM messages WHERE user_id = %s ORDER BY id",
        "ai_usage": "SELECT feature, model, job_id, tokens_in, tokens_out, cost_reported, "
                    "cost_estimated, ok, at FROM ai_usage WHERE user_id = %s ORDER BY id",
        "ads_watched": "SELECT kind, started, done FROM ads WHERE user_id = %s ORDER BY started",
    }
    HIDDEN = {"password", "failed", "ask_profile"}

    def my_data(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        out = {"exported_at": datetime.now(timezone.utc).isoformat(),
               "account": {k: v for k, v in user.items() if k not in HIDDEN and k != "stale"}}
        for name, sql in MY_DATA.items():
            try:
                out[name] = db.many(sql, user["id"])
            except Exception:                         # a table this project does not have
                out[name] = []
        body = json.dumps(out, default=str, ensure_ascii=False, indent=2)
        return Response(body, media_type="application/json", headers={
            "Content-Disposition": f'attachment; filename="lumilearn-my-data-{date.today()}.json"',
            "Cache-Control": "private, no-store"})

    def news_choice(request, data):
        """Say yes or no to study tips by email (withdrawing consent must be as easy as giving it)."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        on = data.get("on") is True
        if not db.do("UPDATE profiles SET news_ok = %s WHERE user_id = %s", on, user["id"]):
            return problem("Please fill in \"About you\" first.")
        import track
        track.note(user["id"], user["email"], "privacy", "tips by email: " + ("yes" if on else "no"))
        return answer({"news_ok": on})

    def privacy_info(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        row = db.one("SELECT news_ok FROM profiles WHERE user_id = %s", user["id"])
        return answer({"news_ok": row["news_ok"] if row else None})

    # ---------- the other pages of the site ----------
    FRESH = {"Cache-Control": "no-cache"}         # "browser: always check for a newer version first"

    def page(request):
        name = request.path_params["name"]
        if name in PAGES and PAGES[name].startswith("legal/"):
            return legal_page(PAGES[name])
        if name in PAGES:
            return FileResponse(HERE / PAGES[name], headers=FRESH)
        return FileResponse(HERE / "404.html", status_code=404, headers=FRESH)

    def css(request):
        return FileResponse(HERE / "site.css", media_type="text/css", headers=FRESH)

    def js(request):
        return FileResponse(HERE / "site.js", media_type="text/javascript", headers=FRESH)

    def lang_js(request):                         # the language button (lang.js)
        return FileResponse(HERE / "lang.js", media_type="text/javascript", headers=FRESH)

    # photos (/images), line icons (/icons) and GSAP (/vendor), saved inside the project.
    # Only simple names like "study.jpg" are allowed, so nobody can ask for other files.
    KINDS = {"jpg": "image/jpeg", "webp": "image/webp", "png": "image/png",
             "svg": "image/svg+xml", "js": "text/javascript"}
    KEEP = {"Cache-Control": "public, max-age=86400"}   # browser keeps them 1 day

    def asset(request):
        folder, name = request.url.path.split("/")[1], request.path_params["name"]
        file = HERE / folder / name
        kind = name.rsplit(".", 1)[-1]
        if (not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,80}", name) or kind not in KINDS
                or not file.is_file()):
            return FileResponse(HERE / "404.html", status_code=404, headers=FRESH)
        return FileResponse(file, media_type=KINDS[kind], headers=KEEP)

    return [Route("/api/cards", see_card),
            Route("/api/cards", takes_json(answer_card), methods=["POST"]),
            Route("/api/scores", takes_json(save_score), methods=["POST"]),
            Route("/api/stats", stats),
            Route("/api/quizzes/{id:int}", quiz_answers),
            Route("/api/contact", takes_json(contact), methods=["POST"]),
            Route("/api/documents", documents),
            Route("/api/current-course", current_course),
            Route("/api/my-data", my_data), Route("/api/privacy", privacy_info),
            Route("/api/privacy/news", takes_json(news_choice), methods=["POST"]),
            Route("/api/documents/{id:int}/delete", takes_json(delete_document), methods=["POST"]),
            Route("/api/documents/{id:int}/file", document_file),
            Route("/site.css", css), Route("/site.js", js), Route("/lang.js", lang_js),
            *[Route(f"/{folder}/{{name:str}}", asset) for folder in ("images", "icons", "vendor")],
            Route("/{name:str}", page)]            # last: any other page, or "not found"
