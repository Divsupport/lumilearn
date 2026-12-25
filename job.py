"""job.py - what THIS app does. The front desk and the kitchen both read this file."""
import threading

from read_doc import ACCEPT

NAME, EMOJI, COLOR = "LumiLearn", "", "#5b4bd6"
TAGLINE = "Turn any course into a quiz that remembers your mistakes."
WARNING = "AI can be wrong. Check the page it shows you."
PRICE = "9.99 € per month"
PRICE_YEAR = "79.99 € per year"   # the real numbers are the Stripe prices
YEAR_MONTHLY = "6.67 €"           # 79.99 / 12
YEAR_SAVE = "Save 33%"            # 12 x 9.99 = 119.88 €. 79.99 is 33% less
INTRO_PRICE = "4.99 €"   # the welcome gift text. The real number is INTRO_PRICE_CENTS
CARDS = True          # show the "Practice today" box

ACTIONS = {
    "quiz": {"title": "Make a quiz from your course", "button": "Make my quiz", "fields": [
        {"name": "doc", "label": "Your course (PDF, Word, PowerPoint, Excel, text...)",
         "type": "file", "accept": ACCEPT, "must": True},
        {"name": "how_many", "label": "How many questions?", "type": "number",
         "start": "5", "must": True}]},
    "ask": {"title": "Ask Lumi", "button": "Ask", "fields": [
        {"name": "question", "label": "Ask anything about your course", "type": "text",
         "must": True, "max": 500}]},
}


class UserMistake(Exception):
    """Something the member can fix, like a wrong file."""


# ---------- speed: keep the search ready ----------
_finders, _lock = {}, threading.Lock()


def warm_up():
    """Load the meaning model when the worker starts, not when the first student asks."""
    from search import Search
    Search(["warm up", "the model is ready"]).find("ready", 1)
    print("Lumi's search is warm.", flush=True)


def finder_for(user_id, pieces, shelf_key=()):
    """Building a search is slow. Build it once per shelf of documents and keep it."""
    from search import Search
    key = (user_id, shelf_key, len(pieces), pieces[0]["text"][:60], pieces[-1]["text"][:60])
    with _lock:
        if key not in _finders:
            if len(_finders) > 50:          # do not keep too many in memory
                _finders.clear()
            _finders[key] = Search([p["text"] for p in pieces])
        return _finders[key]


def run(action, inputs, files, user_id):
    from psycopg.types.json import Jsonb

    import db
    if action == "quiz":
        from quiz import make_quiz
        from read_doc import UnknownKind, read_doc
        name, data = files["doc"]
        try:
            pieces = read_doc(name, data)
        except UnknownKind as error:
            raise UserMistake(f"{error} Please send a PDF, Word, PowerPoint, Excel "
                              "or text file.") from error
        except Exception as error:
            raise UserMistake("I cannot read this file. Is it a scan (only pictures), "
                              "or locked with a password?") from error
        if len(pieces) > 600:
            raise UserMistake("This course is very long. Please send at most 200 pages.")
        import library
        library.save(user_id, name, data, pieces)   # on the shelf: Lumi reads all your documents
        number = inputs["how_many"]
        most = int(inputs.get("max_questions") or 15)       # web.py set it: 15 free, more Premium
        how_many = min(most, max(1, int(number) if number.isdigit() else 5))
        questions = make_quiz(pieces, how_many)
        ids = []                             # the card numbers of THIS quiz, for the score
        for q in questions:
            row = db.one("INSERT INTO cards (user_id, topic, question, data) "
                         "VALUES (%s, %s, %s, %s) ON CONFLICT (user_id, question) "
                         "DO UPDATE SET due = current_date RETURNING id",
                         user_id, q["topic"].lower().strip(), q["question"], Jsonb(q))
            ids.append(row["id"])
        shelf, shelf_key = library.pieces_for(user_id)
        finder_for(user_id, shelf, shelf_key)  # get the tutor ready for all your documents
        return {"blocks": [{"type": "text", "look": "good",
                            "text": f"I made {len(questions)} questions. Let's play!"},
                           {"type": "round", "ids": ids, "doc": name}]}

    import library
    from tutor import ask_tutor, memory_for
    pieces, shelf_key = library.pieces_for(user_id)
    try:
        memory = memory_for(user_id)           # what Lumi remembers about you
    except Exception as error:                 # never let memory stop an answer
        print(f"Lumi's memory failed: {type(error).__name__}", flush=True)
        memory = ""
    reply = ask_tutor(inputs["question"], pieces,
                      finder_for(user_id, pieces, shelf_key) if pieces else None, memory)
    return {"blocks": [{"type": "tutor", "text": reply["text"], "where": reply["where"],
                        "grounded": reply["grounded"], "citations": reply["citations"],
                        "status": reply["status"], "false_premise": reply["false_premise"],
                        "learn_more": reply["learn_more"],
                        "has_documents": bool(pieces)}]}
