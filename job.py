"""job.py - what THIS app does. The front desk and the kitchen both read this file."""
import io

NAME, EMOJI, COLOR = "LumiLearn", "✨", "#3a4a9a"
TAGLINE = "Turn your course into a quiz that remembers your mistakes."
WARNING = "AI can be wrong. Check the page it shows you."
PRICE = "9 € per month"
CARDS = True          # show the "Practice today" box

ACTIONS = {
    "quiz": {"title": "Make a quiz from your course", "button": "Make my quiz", "fields": [
        {"name": "pdf", "label": "Your course (PDF)", "type": "file", "accept": ".pdf",
         "must": True},
        {"name": "how_many", "label": "How many questions? (1 to 15)", "type": "number",
         "start": "5", "must": True}]},
    "ask": {"title": "Ask the tutor", "button": "Ask", "fields": [
        {"name": "question", "label": "Your question about your last course", "type": "text",
         "must": True, "max": 500}]},
}


class UserMistake(Exception):
    """Something the member can fix, like a wrong file."""


def run(action, inputs, files, user_id):
    from psycopg.types.json import Jsonb

    import db
    if action == "quiz":
        from quiz import make_quiz
        from read_pdf import read_pdf
        try:
            pieces = read_pdf(io.BytesIO(files["pdf"][1]))
        except Exception as error:
            raise UserMistake("I cannot read this PDF. Is it a scan, or locked?") from error
        if len(pieces) > 600:
            raise UserMistake("This course is very long. Please send at most 200 pages.")
        db.do("INSERT INTO courses VALUES (%s, %s) ON CONFLICT (user_id) "
              "DO UPDATE SET pieces = EXCLUDED.pieces", user_id, Jsonb(pieces))
        number = inputs["how_many"]
        how_many = min(15, max(1, int(number) if number.isdigit() else 5))
        questions = make_quiz(pieces, how_many)
        for q in questions:
            db.do("INSERT INTO cards (user_id, topic, question, data) VALUES (%s, %s, %s, %s) "
                  "ON CONFLICT DO NOTHING", user_id, q["topic"].lower().strip(), q["question"],
                  Jsonb(q))
        return {"blocks": [{"type": "text", "look": "good",
                            "text": f"I made {len(questions)} questions. Go to Practice today!"}]}

    course = db.one("SELECT pieces FROM courses WHERE user_id = %s", user_id)
    if not course:
        raise UserMistake("Please make a quiz from a course first.")
    from search import Search
    from tutor import ask_tutor
    pieces = course["pieces"]
    text = ask_tutor(inputs["question"], pieces, Search([p["text"] for p in pieces]))
    return {"blocks": [{"type": "text", "text": text}]}
