"""tutor.py - Lumi the tutor. Answers from your course when it can (and shows where),
and explains from what it knows when the course does not have the answer."""
from pydantic import BaseModel

from ai import ask_form


class Answer(BaseModel):
    found_in_course: bool
    page: int          # the [page N] number we used, or 0 when not in the course
    text: str


def ask_tutor(question, pieces=None, finder=None):
    """Returns {"text": ..., "where": "page 3" or None}."""
    found = [pieces[i] for i, _ in finder.find(question, 3)] if pieces and finder else []
    course = "\n\n".join(f'[page {p["page"]}] {p["text"]}' for p in found) or "(no course)"
    a = ask_form(f"""You are Lumi, a kind firefly who teaches.
Explain like you talk to a 5-year-old: short sentences, easy words, and one small
everyday example. At most 5 sentences. No lists, no markdown.

First read the course text. If it answers the question, use it: found_in_course = true,
and page = the [page N] number you used.
If it does not answer the question, still answer from what you know:
found_in_course = false and page = 0.

Course text:
{course}

Question: {question}""", Answer)
    used = [p for p in found if p["page"] == a.page]
    if a.found_in_course and used:
        return {"text": a.text, "where": used[0].get("where") or f"page {a.page}"}
    return {"text": a.text, "where": None}
