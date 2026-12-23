"""Brain. Make a question from one piece of the course, then test the question."""
import random

from pydantic import BaseModel

from ai import ask_form


class Question(BaseModel):
    topic: str               # 1 to 3 words
    question: str
    options: list[str]       # exactly 4
    right_option: int        # 0, 1, 2 or 3
    explanation: str
    quote: str               # the exact words from the course that prove it


class Pick(BaseModel):
    option: int              # 0 to 3, or -1 for "I cannot tell"


def make_question(piece, model=None):
    q = ask_form(f"""Make ONE quiz question from this piece of a course.
- Test understanding, not tiny details.
- 4 options, only one is right. Put its position (0 to 3) in right_option.
- Explain the answer in 2 easy sentences.
- Copy one quote from the course, word for word, that proves the answer.
Course piece:
{piece["text"]}""", Question, model)
    if len(q.options) != 4 or len(set(q.options)) != 4 or not 0 <= q.right_option <= 3:
        return None                              # broken question: throw it away
    if len(q.quote) < 15 or q.quote.lower() not in piece["text"].lower():
        return None                              # made-up proof: throw it away
    right = q.options[q.right_option]            # mix the options
    random.shuffle(q.options)
    q.right_option = q.options.index(right)
    # a second look: can someone answer it using ONLY the course piece?
    options = "\n".join(f"{i}. {o}" for i, o in enumerate(q.options))
    pick = ask_form(f"""Use only this text. Which option is right? Say -1 if you cannot tell
or if more than one is right.
Text: {piece["text"]}
Question: {q.question}
{options}""", Pick, model)
    if pick.option != q.right_option:
        return None
    return {**q.model_dump(), "page": piece["page"],
            "where": piece.get("where") or f'page {piece["page"]}'}


def make_quiz(pieces, how_many=5):
    questions = []
    # try at most 3 pieces for every question we want, then stop
    tries = (random.sample(pieces, len(pieces)) * 2)[: how_many * 3]
    for piece in tries:
        if len(questions) == how_many:
            break
        q = make_question(piece)
        if q and q["question"] not in [x["question"] for x in questions]:
            questions.append(q)
            print("made question", len(questions), "from", q["where"])
    return questions


if __name__ == "__main__":
    from read_pdf import read_pdf
    for q in make_quiz(read_pdf("practice_course.pdf"), 2):
        print("\n", q["question"], q["options"], "-> right:", q["options"][q["right_option"]])
