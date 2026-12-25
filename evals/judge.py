"""evals/judge.py - an AI judge for the 3 things plain code cannot measure well.
Its points are ALWAYS shown as "AI-judged", next to the code-checked numbers, never alone.
Each score: 1 = yes, 0.5 = partly, 0 = no.

Careful: by default the judge is the same model as Lumi (it may be kind to itself).
Use another model with EVAL_JUDGE_MODEL=... for a fairer judge."""
import os
from typing import Literal

from pydantic import BaseModel

from ai import ask_form

JUDGE_MODEL = os.getenv("EVAL_JUDGE_MODEL") or None     # None = the app's model
POINTS = {"yes": 1.0, "partly": 0.5, "no": 0.0}


class Verdict(BaseModel):
    verdict: Literal["yes", "partly", "no"]
    reason: str          # one short sentence


def _ask(prompt):
    v = ask_form(prompt + "\n\nBe strict. Give a verdict and one short reason.", Verdict, JUDGE_MODEL)
    return POINTS[v.verdict], v.reason[:200]


def passages(found):
    return "\n\n".join(f"[{p.get('doc')}, {p.get('where')}] {p['text']}" for p in found) or "(none)"


def faithfulness(answer, found):
    """Is every claim about the course in the answer supported by these passages?"""
    return _ask(f"""Passages:
{passages(found)}

Answer:
{answer}

Question for you: is EVERY statement in the answer that is presented as coming from the
documents supported by the passages? Statements clearly labelled as general knowledge, and
kind words, do not count. An example that starts with "Imagine" or "For example" counts only
if it adds a new fact or says something the passages contradict. yes = all supported, partly = some not supported, no = mostly not.""")


def answer_relevance(question, answer):
    """Does the answer actually answer the question (or honestly say it cannot)?"""
    return _ask(f"""Question: {question}

Answer:
{answer}

Question for you: does the answer directly address the question? An honest "this is not in
your documents" counts as relevant when the documents really do not answer it. If the question
contains a false idea, kindly correcting that idea counts as relevant.
yes = directly answers, partly = vague or half, no = off topic.""")


def context_relevance(question, found):
    """Do the passages the search found contain what is needed to answer?"""
    return _ask(f"""Question: {question}

Passages found by the search:
{passages(found)}

Question for you: do these passages contain the information needed to answer the question,
or to correct it if the question contains a false idea?
yes = clearly, partly = some of it, no = not at all.""")
