"""tutor.py - Lumi the tutor. Answers from your course when it can (and shows where),
and explains from what it knows when the course does not have the answer.
Lumi also REMEMBERS you: your name, your scores, your quizzes, the questions you got right
and wrong, your hard topics and your last chats. So you can ask "what do you think of my
scores?" and get a real, friendly answer about YOU."""
import os
from typing import Literal

from pydantic import BaseModel

from ai import ask_form


class Cite(BaseModel):
    source: int        # the [S1], [S2]... number of a source you used
    quote: str         # a few words copied EXACTLY from that source


class Answer(BaseModel):
    # documents        = the sources answer it
    # not_in_documents = a study question the sources do NOT answer
    # about_me         = about the student (scores, progress, mistakes) - from memory
    # chat             = hello, thanks, small talk
    kind: Literal["documents", "not_in_documents", "about_me", "chat"]
    false_premise: str      # "" or, in a few words, the wrong idea hidden in the question
    cites: list[Cite]       # only for kind = documents
    learn_more: list[str]   # not_in_documents: 1 or 2 short topics to look up, like "learning rate"
    text: str


TOP_K = 4              # how many pieces of the documents Lumi reads for one question
# on  = when the documents do not have it, Lumi says so, then may explain from general knowledge
# off = strict: Lumi only says it is not in the documents (no outside explanation)
GENERAL_KNOWLEDGE = (os.getenv("TUTOR_GENERAL_KNOWLEDGE") or "on").lower() != "off"

# what the label under the answer says. The CODE decides it, never the AI alone.
STATUSES = ("grounded", "unchecked", "not_in_documents", "about_me", "chat", "no_documents")


def learn_more_links(topics):
    """'Learn more' links. The AI only gives TOPICS; the code builds the links to a
    Wikipedia search, so a link can never be made up or point to a fake page."""
    import re
    from urllib.parse import quote
    out = []
    for t in topics[:2]:
        t = re.sub(r"[^\w\s'\-]", "", str(t)).strip()[:60]
        if len(t) >= 3 and t.lower() not in [o["topic"].lower() for o in out]:
            out.append({"topic": t, "site": "Wikipedia",
                        "url": "https://en.wikipedia.org/w/index.php?search=" + quote(t)})
    return out


def decide(kind, citations, has_documents):
    """grounded         = at least one citation passed the word-for-word check
    unchecked        = Lumi says it is in the documents, but no quote could be found there
    not_in_documents = Lumi says the documents do not answer it (honest "I don't know")"""
    if kind == "about_me":
        return "about_me"
    if kind == "chat":
        return "chat"
    if not has_documents:
        return "no_documents"
    if kind == "documents":
        return "grounded" if any(c["verified"] for c in citations) else "unchecked"
    return "not_in_documents"


def _plain(text):
    """Lower case, one space, simple quotes: so 'the same words' are found again."""
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return " ".join(text.lower().split())


def check_cites(cites, found):
    """The code checks every citation (no AI involved):
    * the source number must be one of the pieces the search REALLY gave Lumi,
    * the quote must appear word for word in that piece, else we show the piece start instead.
    Same source twice = shown once. Gives the list the page shows."""
    out, seen = [], set()
    for c in cites:
        if not 1 <= c.source <= len(found) or c.source in seen:
            continue                                   # made-up source number: thrown away
        seen.add(c.source)
        p = found[c.source - 1]
        quote = " ".join(c.quote.split())
        verified = len(quote) >= 12 and _plain(quote) in _plain(p["text"])
        from library import pdf_page
        out.append({"doc_id": p.get("doc_id"), "doc": p.get("doc") or "your course",
                    "where": p.get("where") or f'page {p.get("page")}',
                    "page": pdf_page(p.get("where")), "can_open": bool(p.get("can_open")),
                    "quote": quote if verified else "", "verified": verified,
                    "passage": p["text"][:1200]})
    return out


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


def ask_tutor(question, pieces=None, finder=None, memory="", top_k=TOP_K,
              general=GENERAL_KNOWLEDGE):
    """Returns {"text", "status", "grounded", "citations", "false_premise", "where"}.
    grounded = true only when at least one citation passed the code checks."""
    found = [pieces[i] for i, _ in finder.find(question, top_k)] if pieces and finder else []
    sources = "\n\n".join(f'[S{n}] (document "{p.get("doc") or "course"}", '
                           f'{p.get("where") or "page " + str(p["page"])})\n{p["text"]}'
                           for n, p in enumerate(found, 1)) or "(no documents uploaded)"
    outside = ("Then really help: give a clear, correct answer from general knowledge in "
               "3 to 4 sentences, and say that this part is general knowledge, not from their "
               "documents. Never just say you do not know. If you are not sure of a fact, say so. "
               "Never write a link, a website or a book title yourself. Instead put 1 or 2 short "
               "topics to look up in learn_more (like 'learning rate'). Never write the word 'learn_more' "
               "in your answer: the app shows the links under it by itself."
               if general else
               "Do NOT explain it from outside knowledge. Say kindly that you can only answer "
               "from their documents, and suggest uploading a document that covers it.")
    a = ask_form(f"""You are Lumi, a kind, warm firefly who teaches and who KNOWS this student.
You talk like a friendly study buddy: easy words, short sentences, a little cheerful, never
robotic. Use their first name sometimes. At most 6 sentences. No lists, no markdown.

What you remember about this student (from the app):
{memory or "(nothing yet)"}

Choose the kind of answer:
- about_me: they ask about themselves (scores, quizzes, progress, mistakes, what to study).
  Answer from your memory with real numbers and real topics. Be honest and kind: praise what
  went well, name what to work on, give one small next step. Never invent numbers. cites = [].
- documents: the sources below REALLY answer the question. Answer ONLY with what they say.
  For every source you used add a cite: its number and a short quote (5 to 20 words) copied
  EXACTLY, letter for letter, from that source. You may add ONE small everyday example, but
  start it with "Imagine" or "For example", and never add facts that the sources do not say
  (the example must only picture what the sources already say, the same way round).
- not_in_documents: a study question the sources do not answer. Start by saying clearly
  that it is not in their documents. {outside} cites = [].
  (learn_more = [] for every other kind.)
- chat: hello, thanks or small talk. cites = [].

Wrong ideas: if the question takes something for granted that is false, or that the sources
say the opposite of, write that wrong idea in false_premise (a few words) and correct it
kindly in your answer, using the sources. Never agree with a wrong idea. Otherwise
false_premise = "".

Never cite a source that does not support what you said. Never invent a source number,
a page, a name or a number. If you are not sure, say you are not sure.
Remember the last chats, so a follow-up like "and why?" makes sense.
Do not start every answer the same way. No "Great question!".

Sources from the student's documents:
{sources}

Question: {question}""", Answer)
    citations = check_cites(a.cites, found) if a.kind == "documents" else []
    status = decide(a.kind, citations, bool(pieces))
    premise = " ".join(a.false_premise.split())[:200]
    if premise.lower() in ("none", "n/a", "no", "false", "-"):
        premise = ""
    links = learn_more_links(a.learn_more) if general and status in (
        "not_in_documents", "no_documents") else []
    return {"text": a.text, "status": status, "grounded": status == "grounded",
            "citations": citations, "false_premise": premise, "learn_more": links,
            "where": citations[0]["where"] if citations else None}
