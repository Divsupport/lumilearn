"""evals/run.py - the LumiLearn exam for Lumi's search and answers. Repeat it any time.

Run (Mac):     uv run python -m evals.run
Run (server):  docker compose exec web uv run --no-sync python -m evals.run

  --label "after prompt change"   a name for this run
  --search hybrid:4,words:3       search settings to compare (mode:how_many)
  --answers hybrid:4              settings for the full answer test (uses the AI)
  --no-judge                      skip the AI judge (faster, cheaper, code checks only)
  --only answerable,misleading    only some question types
  --limit 10                      only the first 10 questions (a quick try)

Part 1, SEARCH (no AI, free): for every setting, precision, recall, hit@1, MRR, speed.
Part 2, ANSWERS (uses the AI): Lumi answers every question. Code checks: right behaviour,
abstention, unsupported answers, citation accuracy, quotes. The AI judge adds
faithfulness, answer relevance and context relevance (marked as AI-judged)."""
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import ai
import costs
from evals import metrics
from read_doc import read_doc
from search import Search
from tutor import ask_tutor

HERE = Path(__file__).parent
DOCS = {"practice_course.pdf": HERE.parent / "practice_course.pdf",
        "biology_notes.md": HERE / "docs" / "biology_notes.md"}
SEARCH_DEFAULT = "hybrid:3,hybrid:4,hybrid:5,words:3,words:4,meaning:3,meaning:4"
ANSWERS_DEFAULT = "hybrid:4"        # what the app uses today (tutor.TOP_K = 4)


def load_pieces():
    """Read the documents with the SAME reader the app uses, one shelf like a member's."""
    pieces = []
    for n, (name, path) in enumerate(DOCS.items(), 1):
        for p in read_doc(name, path.read_bytes()):
            pieces.append({**p, "doc": name, "doc_id": n, "can_open": False})
    return pieces


def load_dataset(only=None, limit=None):
    text = (HERE / "dataset.jsonl").read_text()
    items = [json.loads(line) for line in text.splitlines() if line.strip()]
    if only:
        items = [i for i in items if i["type"] in only]
    if limit:
        items = items[:limit]
    return items, hashlib.sha256(text.encode()).hexdigest()[:12]


def parse_configs(text):
    out = []
    for part in text.split(","):
        mode, k = part.strip().split(":")
        out.append((mode, int(k)))
    return out


def search_part(items, pieces, configs):
    """Part 1. Only questions whose answer IS in the documents have gold places."""
    rows, finders = {}, {}
    with_gold = [i for i in items if i.get("gold")]
    for mode, k in configs:
        if mode not in finders:
            finders[mode] = Search([p["text"] for p in pieces], mode)
        scores, ms = [], []
        for item in with_gold:
            start = time.perf_counter()
            found = [pieces[i] for i, _ in finders[mode].find(item["question"], k)]
            ms.append((time.perf_counter() - start) * 1000)
            scores.append(metrics.retrieval_scores(found, item["gold"]))
        name = f"{mode}:{k}"
        rows[name] = {"questions": len(with_gold),
                      **{m: metrics.mean([s[m] for s in scores]) for m in ("precision", "recall", "hit1", "mrr")},
                      "ms_avg": metrics.mean(ms), "ms_p95": metrics.percentile(ms, 0.95)}
        print(f"  {name:10} precision {rows[name]['precision']:.2f}  recall {rows[name]['recall']:.2f}  "
              f"hit@1 {rows[name]['hit1']:.2f}  MRR {rows[name]['mrr']:.2f}  {rows[name]['ms_avg']:.1f} ms")
    return rows, finders


def answer_part(items, pieces, finders, mode, k, use_judge):
    """Part 2. Lumi answers like in the app (no memory, so only the documents count)."""
    from evals import judge
    finder = finders.get(mode) or Search([p["text"] for p in pieces], mode)
    cases = []
    for n, item in enumerate(items, 1):
        start = time.perf_counter()
        found = [pieces[i] for i, _ in finder.find(item["question"], k)]
        retrieval_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        try:
            reply = ask_tutor(item["question"], pieces, finder, "", top_k=k)
        except Exception as error:                 # a broken answer is a failed case, not a crash
            reply = {"text": f"(error: {type(error).__name__})", "status": "error",
                     "citations": [], "false_premise": ""}
        ms = (time.perf_counter() - start) * 1000
        ok, reason = metrics.behaviour(item, reply)
        hits, count = metrics.citation_hits(item, reply)
        case = {"config": f"{mode}:{k}", "id": item["id"], "type": item["type"],
                "question": item["question"], "ok": ok, "reason": reason,
                "status": reply["status"], "answer": reply["text"],
                "false_premise": reply.get("false_premise", ""),
                "citations": [{"doc": c["doc"], "where": c["where"], "verified": c["verified"]}
                              for c in reply.get("citations") or []],
                "cite_hits": hits, "cite_count": count,
                "quotes_ok": sum(1 for c in reply.get("citations") or [] if c["verified"]),
                "unsupported": metrics.unsupported(item, reply),
                "words_ok": metrics.has_words(reply["text"], item["must_have"])
                if item["type"] == "answerable" else None,
                "ms": ms, "retrieval_ms": retrieval_ms,
                "retrieved": [list(metrics.place(p)) for p in found]}
        if item["type"] == "answerable" and not case["words_ok"] and ok:
            case["reason"] = "grounded, but the expected words are missing"
        if use_judge and reply["status"] != "error":
            case["answer_relevance"], case["why_relevance"] = judge.answer_relevance(item["question"], reply["text"])
            if item.get("gold"):                    # only where the documents have the answer
                case["faithfulness"], case["why_faithful"] = judge.faithfulness(reply["text"], found)
                case["context_relevance"], case["why_context"] = judge.context_relevance(item["question"], found)
        mark = "✓" if ok else "✗"
        print(f"  {mark} {item['id']} {reply['status']:16} {ms / 1000:5.1f}s  {item['question'][:60]}")
        cases.append(case)
    return cases


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evaluate Lumi's search and answers.")
    ap.add_argument("--label", default="")
    ap.add_argument("--search", default=SEARCH_DEFAULT)
    ap.add_argument("--answers", default=ANSWERS_DEFAULT, help='"" to skip the answer test')
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)

    started = datetime.now(timezone.utc)
    items, data_hash = load_dataset([t for t in args.only.split(",") if t], args.limit or None)
    pieces = load_pieces()
    print(f"Dataset {data_hash}: {len(items)} questions. Documents: {len(DOCS)} "
          f"({len(pieces)} pieces). Model: {ai.MODEL}\n\nPart 1: search")
    retrieval, finders = search_part(items, pieces, parse_configs(args.search))

    answers, cases = {}, []
    before = dict(costs.TALLY)
    for mode, k in (parse_configs(args.answers) if args.answers else []):
        print(f"\nPart 2: answers with {mode}:{k}" + ("" if args.no_judge else " (+ AI judge)"))
        with ai.tagged("eval"):
            done = answer_part(items, pieces, finders, mode, k, not args.no_judge)
        answers[f"{mode}:{k}"] = metrics.summarise(done)
        cases += done
    usage = {key: costs.TALLY[key] - before[key] for key in costs.TALLY}
    from evals import judge
    run = {"started": started.isoformat(), "label": args.label, "model": ai.MODEL,
           "judge_model": None if args.no_judge else (judge.JUDGE_MODEL or ai.MODEL),
           "dataset_hash": data_hash, "dataset_size": len(items),
           "types": {t: sum(1 for i in items if i["type"] == t) for t in sorted({i["type"] for i in items})},
           "retrieval": retrieval, "answers": answers, "usage": usage}
    from evals import store
    file, run_id = store.save(run, cases)
    report(run, cases)
    print(f"\nSaved: {file}" + (f"  (database run #{run_id})" if run_id else ""))
    return run


def pct(v):
    return "  n/a" if v is None else f"{v * 100:4.0f}%"


def report(run, cases):
    for name, s in run["answers"].items():
        print(f"\nResults for {name}  ({s['cases']} questions)")
        print("  CODE-CHECKED")
        print(f"    right behaviour overall      {pct(s['behaviour_ok'])}")
        print(f"    grounded on answerable       {pct(s['grounded_on_answerable'])}")
        print(f"    expected words in answer     {pct(s['answer_correct'])}")
        print(f"    correct abstention           {pct(s['correct_abstention'])}")
        print(f"    wrong idea caught            {pct(s['premise_caught'])}")
        print(f"    unsupported answers          {pct(s['hallucination_rate'])}   (lower is better)")
        print(f"    over-abstention              {pct(s['over_abstention'])}   (lower is better)")
        print(f"    citation accuracy            {pct(s['citation_accuracy'])}")
        print(f"    quotes verified              {pct(s['quote_verified'])}")
        print(f"    response time avg / P95      {(s['ms_avg'] or 0) / 1000:.1f}s / {(s['ms_p95'] or 0) / 1000:.1f}s")
        print("  AI-JUDGED (one model's opinion)")
        print(f"    faithfulness                 {pct(s['faithfulness'])}")
        print(f"    answer relevance             {pct(s['answer_relevance'])}")
        print(f"    context relevance            {pct(s['context_relevance'])}")
        fails = [c for c in cases if c["config"] == name and (not c["ok"] or c["reason"])]
        if fails:
            print(f"  FAILED OR WEAK CASES ({len(fails)}):")
            for c in fails:
                print(f"    {c['id']} [{c['type']}] {c['reason']}\n      Q: {c['question']}\n      A: {c['answer'][:160]}")
    u = run["usage"]
    print(f"\nAI usage for this run: {u['calls']} calls, {u['tokens_in']:,} tokens in, "
          f"{u['tokens_out']:,} out" + (f", real cost ${u['cost_reported']:.4f}" if u["with_cost"] else ""))


if __name__ == "__main__":
    main()
