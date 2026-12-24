"""tutor.py - Lumi the tutor. Answers from your course when it can (and shows where),
and explains from what it knows when the course does not have the answer.
Lumi also REMEMBERS you: your name, your scores, your quizzes, the questions you got right
and wrong, your hard topics and your last chats. So you can ask "what do you think of my
scores?" and get a real, friendly answer about YOU."""
from pydantic import BaseModel

from ai import ask_form


class Answer(BaseModel):
    found_in_course: bool
    page: int          # the [page N] number we used, or 0 when not in the course
    text: str


def _ago(when, now):
    days = (now - when).days
    return "today" if days < 1 else "yesterday" if days < 2 else f"{days} days ago"


def memory_for(user_id):
    """Everything Lumi knows about this member, written as short notes for the AI."""
    import db
    now = db.one("SELECT now() AS t")["t"]
    notes = []
    me = db.one("SELECT u.plan, u.created, p.full_name FROM users u "
                "LEFT JOIN profiles p ON p.user_id = u.id WHERE u.id = %s", user_id)
    if not me:
        return "(nothing yet)"
    if me["full_name"]:
        notes.append(f"Name: {me['full_name']} (call them by their first name).")
    notes.append(f"Plan: {'Premium' if me['plan'] == 'pro' else 'Free'}. "
                 f"Learning with LumiLearn since {_ago(me['created'], now)}.")

    scores = db.many("SELECT right_ones, total, created FROM scores WHERE user_id = %s "
                     "ORDER BY created DESC LIMIT 10", user_id)
    if scores:
        lines = [f"{s['right_ones']}/{s['total']} ({_ago(s['created'], now)})" for s in scores]
        notes.append("Quiz scores, newest first: " + ", ".join(lines) + ".")
        all_ = db.one("SELECT count(*) AS n, sum(right_ones) AS r, sum(total) AS t, "
                      "max(right_ones::float / nullif(total, 0)) AS best FROM scores "
                      "WHERE user_id = %s", user_id)
        if all_["t"]:
            notes.append(f"All time: {all_['n']} quizzes, {round(100 * all_['r'] / all_['t'])}% "
                         f"right on average, best quiz {round(100 * (all_['best'] or 0))}%.")
        if len(scores) >= 2:
            new = scores[0]["right_ones"] / max(1, scores[0]["total"])
            old = scores[-1]["right_ones"] / max(1, scores[-1]["total"])
            trend = "going up" if new > old else "going down" if new < old else "about the same"
            notes.append(f"Trend over these quizzes: {trend}.")
    else:
        notes.append("No quiz finished yet.")

    hard = db.many("SELECT topic, sum(asked) AS asked, sum(correct) AS correct FROM cards "
                   "WHERE user_id = %s AND asked > 0 GROUP BY topic "
                   "ORDER BY sum(correct)::float / sum(asked), sum(asked) DESC LIMIT 4", user_id)
    if hard:
        notes.append("Topics, hardest first: " + "; ".join(
            f"{h['topic']} ({h['correct']}/{h['asked']} right)" for h in hard) + ".")
    strong = db.one("SELECT count(*) AS n FROM cards WHERE user_id = %s AND box >= 4", user_id)
    if strong and strong["n"]:
        notes.append(f"Cards they now know well: {strong['n']}.")
    due = db.one("SELECT count(*) AS n FROM cards WHERE user_id = %s AND due <= current_date",
                 user_id)
    if due and due["n"]:
        notes.append(f"Cards waiting in 'Practice today': {due['n']}.")

    misses = db.many("SELECT question, chosen, answer FROM answers WHERE user_id = %s "
                     "AND NOT right_one ORDER BY at DESC LIMIT 5", user_id)
    if misses:
        notes.append("Recent mistakes: " + " | ".join(
            f'"{m["question"][:120]}" they said "{m["chosen"][:60]}", right is "{m["answer"][:60]}"'
            for m in misses) + ".")
    wins = db.many("SELECT question FROM answers WHERE user_id = %s AND right_one "
                   "ORDER BY at DESC LIMIT 3", user_id)
    if wins:
        notes.append("Recent right answers: " + " | ".join(
            f'"{w["question"][:100]}"' for w in wins) + ".")

    course = db.one("SELECT last_input FROM users WHERE id = %s", user_id)
    if course and course["last_input"]:
        notes.append(f'Their last upload or question: "{course["last_input"][:150]}".')
    doing = db.many("SELECT action, detail, at FROM activity WHERE user_id = %s "
                    "AND action IN ('upload', 'score', 'question', 'ad-upload', 'ad-question', "
                    "'premium', 'login') "
                    "ORDER BY at DESC LIMIT 8", user_id)
    if doing:
        notes.append("Recent activity: " + "; ".join(
            f"{d['action']}{' ' + d['detail'][:60] if d['detail'] else ''} ({_ago(d['at'], now)})"
            for d in doing) + ".")

    talks = db.many("SELECT inputs->>'question' AS q, result FROM jobs WHERE user_id = %s "
                    "AND action = 'ask' AND status = 'done' ORDER BY id DESC LIMIT 5", user_id)
    said = []
    for t in reversed(talks):
        blocks = (t["result"] or {}).get("blocks") or [{}]
        said.append(f'They asked "{(t["q"] or "")[:150]}", you said "{blocks[0].get("text", "")[:200]}"')
    if said:
        notes.append("Your last chats (oldest first): " + " | ".join(said) + ".")
    return "\n".join("- " + n for n in notes)


def ask_tutor(question, pieces=None, finder=None, memory=""):
    """Returns {"text": ..., "where": "page 3" or None}."""
    found = [pieces[i] for i, _ in finder.find(question, 3)] if pieces and finder else []
    course = "\n\n".join(f'[page {p["page"]}] {p["text"]}' for p in found) or "(no course)"
    a = ask_form(f"""You are Lumi, a kind, warm firefly who teaches and who KNOWS this student.
You talk like a friendly study buddy: easy words, short sentences, a little cheerful, never
robotic. Use their first name sometimes. At most 6 sentences. No lists, no markdown.

What you remember about this student (from the app):
{memory or "(nothing yet)"}

How to answer:
- If they ask about themselves (their scores, quizzes, progress, mistakes, what to study,
  how they are doing), answer from your memory with real numbers and real topics. Be honest
  and kind: praise what went well, name what to work on, and give one small next step
  (like "practise the cards on X today"). Never invent numbers you do not have.
- If they ask about the course, first read the course text. If it answers the question,
  use it: found_in_course = true, and page = the [page N] number you used. Add one small
  everyday example. If it helps, link it to something they got wrong before.
- If the course does not answer it, still answer from what you know:
  found_in_course = false and page = 0.
- Remember the last chats, so a follow-up like "and why?" makes sense.
- Do not start every answer the same way. No "Great question!".

Course text:
{course}

Question: {question}""", Answer)
    used = [p for p in found if p["page"] == a.page]
    if a.found_in_course and used:
        return {"text": a.text, "where": used[0].get("where") or f"page {a.page}"}
    return {"text": a.text, "where": None}
