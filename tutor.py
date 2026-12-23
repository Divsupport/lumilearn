"""The tutor answers questions, only from your course, with the page."""
from pydantic import BaseModel

from ai import ask_form


class Answer(BaseModel):
    in_the_course: bool
    text: str
    page: int


def ask_tutor(question, pieces, finder):
    found = [pieces[i] for i, _ in finder.find(question, 4)]
    course = "\n\n".join(f'[page {p["page"]}] {p["text"]}' for p in found)
    a = ask_form(f"""Answer the student using ONLY the course text below.
Use easy words, at most 4 sentences. Give the page you used.
Not in the text? Then in_the_course is false.
Course text:
{course}

Student: {question}""", Answer)
    if not a.in_the_course or a.page not in [p["page"] for p in found]:
        return "I cannot find that in your course."
    return f"{a.text}\n\n📖 Page {a.page}"
