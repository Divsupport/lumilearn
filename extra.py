"""extra.py - things only LumiLearn needs: courses, quiz cards, scores, contact messages,
and the other pages of the site (pricing, FAQ, about, contact)."""
import re
from datetime import date
from pathlib import Path

from starlette.responses import FileResponse
from starlette.routing import Route

from boxes import next_box, next_day

HERE = Path(__file__).parent
PAGES = {"pricing": "pricing.html", "contact": "contact.html", "faq": "faq.html",
         "about": "about.html"}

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
CREATE TABLE IF NOT EXISTS messages (
    id bigserial PRIMARY KEY,
    user_id bigint REFERENCES users ON DELETE SET NULL,
    name text NOT NULL,
    email text NOT NULL,
    topic text NOT NULL,
    text text NOT NULL,
    created timestamptz NOT NULL DEFAULT now());
"""


def make_routes(who, takes_json, answer, problem):
    import db

    def see_card(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        wanted = request.query_params.get("id", "")
        if wanted.isdigit():                       # one card of a quiz you are playing
            card = db.one("SELECT id, data FROM cards WHERE id = %s AND user_id = %s "
                          "AND due <= current_date", int(wanted), me)
        else:                                      # the next card Lumi picked for today
            card = db.one("SELECT id, data FROM cards WHERE user_id = %s "
                          "AND due <= current_date ORDER BY due, box, id LIMIT 1", me)
        due = db.one("SELECT count(*) AS n FROM cards WHERE user_id = %s "
                     "AND due <= current_date", me)["n"]
        topics = db.many("SELECT topic, sum(correct) * 100 / sum(asked) AS score FROM cards "
                         "WHERE user_id = %s AND asked > 0 GROUP BY topic ORDER BY 2", me)
        topics = [{"topic": t["topic"], "score": int(t["score"])} for t in topics]
        weak = [t["topic"] for t in topics if t["score"] < 70][:2]
        plan = (f"Questions to answer today: {due}." if due
                else "🎉 Nothing to answer. Make a new quiz, or come back tomorrow.")
        if weak:
            plan += " Read again: " + " and ".join(weak) + "."
        # we do NOT send the right answer, or people could peek
        return answer({"plan": plan, "topics": topics, "due": due, "card": card and {
            "id": card["id"], "question": card["data"]["question"],
            "options": card["data"]["options"]}})

    def answer_card(request, data):
        user = who(request)
        card = user and db.one("SELECT * FROM cards WHERE id = %s AND user_id = %s "
                               "AND due <= current_date", int(data.get("id") or 0), user["id"])
        if not card:
            return problem("This card is not for today.", 404)
        q = card["data"]
        good = q["options"][q["right_option"]]
        right = data.get("choice") == good
        box = next_box(card["box"], right)
        db.do("UPDATE cards SET box = %s, due = %s, asked = asked + 1, "
              "correct = correct + %s WHERE id = %s AND due = %s",
              box, next_day(box, date.today()), int(right), card["id"], card["due"])
        return answer({"right": right, "answer": good, "explanation": q["explanation"],
                       "quote": q["quote"], "page": q["page"],
                       "where": q.get("where") or f'page {q["page"]}'})

    def save_score(request, data):
        """At the end of a quiz: 8 right out of 10."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        try:
            right, total = int(data.get("right")), int(data.get("total"))
        except (TypeError, ValueError):
            return problem("I could not read this score.")
        if not 0 <= right <= total <= 50:
            return problem("I could not read this score.")
        db.do("INSERT INTO scores (user_id, right_ones, total) VALUES (%s, %s, %s)",
              user["id"], right, total)
        import track
        track.note(user["id"], user["email"], "score", f"{right} / {total}")
        return answer({"ok": True})

    def stats(request):
        """The numbers for "Your progress"."""
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        row = db.one("""SELECT count(*) AS cards, count(*) FILTER (WHERE box = 4) AS mastered,
            coalesce(sum(asked), 0) AS asked, coalesce(sum(correct), 0) AS correct
            FROM cards WHERE user_id = %s""", me)
        last = db.many("SELECT right_ones, total, created FROM scores WHERE user_id = %s "
                       "ORDER BY id DESC LIMIT 7", me)
        quizzes = db.one("SELECT count(*) AS n FROM scores WHERE user_id = %s", me)["n"]
        return answer({
            "cards": row["cards"], "mastered": row["mastered"], "quizzes": quizzes,
            "accuracy": round(row["correct"] * 100 / row["asked"]) if row["asked"] else None,
            "last": [{"right": s["right_ones"], "total": s["total"],
                      "day": s["created"].strftime("%d %b")} for s in reversed(last)]})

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
        if user:
            import track
            track.note(user["id"], user["email"], "contact", topic)
        return answer({"ok": True})

    # ---------- the other pages of the site ----------
    FRESH = {"Cache-Control": "no-cache"}         # "browser: always check for a newer version first"

    def page(request):
        name = request.path_params["name"]
        if name in PAGES:
            return FileResponse(HERE / PAGES[name], headers=FRESH)
        return FileResponse(HERE / "404.html", status_code=404, headers=FRESH)

    def css(request):
        return FileResponse(HERE / "site.css", media_type="text/css", headers=FRESH)

    def js(request):
        return FileResponse(HERE / "site.js", media_type="text/javascript", headers=FRESH)

    return [Route("/api/cards", see_card),
            Route("/api/cards", takes_json(answer_card), methods=["POST"]),
            Route("/api/scores", takes_json(save_score), methods=["POST"]),
            Route("/api/stats", stats),
            Route("/api/contact", takes_json(contact), methods=["POST"]),
            Route("/site.css", css), Route("/site.js", js),
            Route("/{name:str}", page)]            # last: any other page, or "not found"
