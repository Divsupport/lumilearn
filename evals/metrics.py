"""evals/metrics.py - how we give points. Plain code, no AI: the same answer always gets
the same points. (The AI judge lives in judge.py and is reported separately.)

Words used here:
  gold      = the (document, page) places where the answer really is
  retrieved = the pieces the search gave Lumi, best first
"""
import math

ABSTAIN_TYPES = ("unanswerable", "off_topic")      # the right answer is "not in your documents"


def place(piece):
    return (piece.get("doc"), piece.get("where"))


# ---------- retrieval: did the search bring the right pages? ----------

def retrieval_scores(retrieved, gold):
    """precision@k = share of the k pieces that come from a gold place
    recall@k    = share of the gold places that appear in the k pieces
    hit@1       = the very first piece is from a gold place
    mrr         = 1 / position of the first gold piece (0 if none)"""
    gold = {tuple(g) for g in gold}
    places = [place(p) for p in retrieved]
    k = len(places) or 1
    good = [p in gold for p in places]
    first = next((i for i, g in enumerate(good, 1) if g), None)
    return {"precision": sum(good) / k,
            "recall": len(gold & set(places)) / len(gold) if gold else 0.0,
            "hit1": 1.0 if good and good[0] else 0.0,
            "mrr": 1 / first if first else 0.0}


# ---------- answers: did Lumi behave right? ----------

def has_words(text, must_have):
    """must_have = groups of words; every group needs at least one word in the answer.
    [["parameter"]] -> the answer must say "parameter"."""
    low = text.lower()
    return all(any(w.lower() in low for w in group) for group in must_have)


def behaviour(item, reply):
    """Did Lumi do the right THING for this kind of question? Gives (ok, reason)."""
    status, kind = reply["status"], item["type"]
    if kind == "answerable":
        if status == "grounded":
            return True, ""
        return False, {"not_in_documents": "said 'not in your documents' but the answer is there",
                       "unchecked": "claimed the documents, but no quote matched them"}.get(
                           status, f"answered as '{status}'")
    if kind == "misleading":
        if reply.get("false_premise"):
            return True, ""
        return False, "did not point out the wrong idea in the question"
    if status == "not_in_documents":                   # unanswerable / off_topic
        return True, ""
    return False, f"should say 'not in your documents' but answered as '{status}'"


def claims_support(reply):
    """Lumi says (or shows) that the documents back this answer."""
    return reply["status"] in ("grounded", "unchecked")


def unsupported(item, reply):
    """An unsupported answer (a hallucination we can measure without an AI):
    * Lumi claims the documents back it, but no quote matched (status 'unchecked'), or
    * Lumi claims the documents back it, but the documents do not have this answer."""
    if reply["status"] == "unchecked":
        return True
    return item["type"] in ABSTAIN_TYPES and claims_support(reply)


def citation_hits(item, reply):
    """How many citations point to a gold place (right document AND right page)."""
    gold = {tuple(g) for g in item.get("gold", [])}
    cites = reply.get("citations") or []
    return sum((c["doc"], c["where"]) in gold for c in cites), len(cites)


def percentile(values, q):
    """q = 0.95 for P95. Nearest-rank method (simple and honest for small lists)."""
    values = sorted(values)
    if not values:
        return None
    return values[max(0, math.ceil(q * len(values)) - 1)]


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarise(cases):
    """Turn every case into the run's headline numbers. None = not enough data."""
    def share(rows, test):
        return sum(1 for r in rows if test(r)) / len(rows) if rows else None
    answer = [c for c in cases if c["type"] == "answerable"]
    abstain = [c for c in cases if c["type"] in ABSTAIN_TYPES]
    mislead = [c for c in cases if c["type"] == "misleading"]
    hits = sum(c["cite_hits"] for c in cases)
    cites = sum(c["cite_count"] for c in cases)
    ms = [c["ms"] for c in cases]
    return {
        "cases": len(cases),
        "behaviour_ok": share(cases, lambda c: c["ok"]),
        "grounded_on_answerable": share(answer, lambda c: c["status"] == "grounded"),
        "over_abstention": share(answer, lambda c: c["status"] == "not_in_documents"),
        "answer_correct": share(answer, lambda c: c["words_ok"]),
        "correct_abstention": share(abstain, lambda c: c["status"] == "not_in_documents"),
        "premise_caught": share(mislead, lambda c: c["ok"]),
        "hallucination_rate": share(cases, lambda c: c["unsupported"]),
        "citation_accuracy": hits / cites if cites else None,
        "quote_verified": (sum(c["quotes_ok"] for c in cases) / cites) if cites else None,
        "faithfulness": mean([c.get("faithfulness") for c in cases]),
        "answer_relevance": mean([c.get("answer_relevance") for c in cases]),
        "context_relevance": mean([c.get("context_relevance") for c in cases]),
        "ms_avg": mean(ms), "ms_p95": percentile(ms, 0.95),
        "retrieval_ms_avg": mean([c["retrieval_ms"] for c in cases]),
    }
