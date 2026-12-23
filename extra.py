"""extra.py - things only LumiLearn needs: a table for courses and a table for quiz cards."""
from datetime import date

from starlette.routing import Route

from boxes import next_box, next_day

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
"""


def make_routes(who, takes_json, answer, problem):
    import db

    def see_card(request):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        me = user["id"]
        card = db.one("SELECT id, data FROM cards WHERE user_id = %s AND due <= current_date "
                      "ORDER BY due, box, id LIMIT 1", me)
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
        return answer({"plan": plan, "topics": topics, "card": card and {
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
                       "quote": q["quote"], "page": q["page"]})

    return [Route("/api/cards", see_card), Route("/api/cards", takes_json(answer_card),
                                                 methods=["POST"])]
