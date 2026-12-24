"""evals/store.py - keep every evaluation run, so runs can be compared (and shown on the
dashboard). Always writes a JSON file in evals/results/. With a database it also saves
the run in the eval_runs and eval_cases tables."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

RESULTS = Path(__file__).parent / "results"

TABLES = """
CREATE TABLE IF NOT EXISTS eval_runs (
    id bigserial PRIMARY KEY,
    started timestamptz NOT NULL,
    finished timestamptz NOT NULL DEFAULT now(),
    label text NOT NULL DEFAULT '',
    model text NOT NULL,
    judge_model text,
    dataset_hash text NOT NULL,
    dataset_size int NOT NULL,
    retrieval jsonb NOT NULL,
    answers jsonb NOT NULL,
    usage jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS eval_cases (
    id bigserial PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES eval_runs ON DELETE CASCADE,
    config text NOT NULL,
    case_id text NOT NULL,
    type text NOT NULL,
    question text NOT NULL,
    ok boolean NOT NULL,
    reason text NOT NULL DEFAULT '',
    status text NOT NULL,
    answer text NOT NULL,
    details jsonb NOT NULL);
CREATE INDEX IF NOT EXISTS eval_cases_run ON eval_cases (run_id, ok)
"""


def setup():
    import db
    with db.pool.connection() as line:
        line.execute("SELECT pg_advisory_xact_lock(3)")
        for command in TABLES.split(";"):
            if command.strip():
                line.execute(command)


def save(run, cases):
    """run = the headline numbers, cases = every question's result. Gives (file, run id)."""
    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    file = RESULTS / f"run-{stamp}.json"
    file.write_text(json.dumps({"run": run, "cases": cases}, indent=1, default=str))
    run_id = None
    if os.getenv("DATABASE_URL"):
        import db
        from psycopg.types.json import Jsonb
        setup()
        run_id = db.one("""INSERT INTO eval_runs (started, label, model, judge_model, dataset_hash,
            dataset_size, retrieval, answers, usage) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id""", run["started"], run["label"], run["model"], run["judge_model"],
                        run["dataset_hash"], run["dataset_size"], Jsonb(run["retrieval"]),
                        Jsonb(run["answers"]), Jsonb(run["usage"]))["id"]
        with db.pool.connection() as line:
            for c in cases:
                line.execute("""INSERT INTO eval_cases (run_id, config, case_id, type, question, ok,
                    reason, status, answer, details) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                             (run_id, c["config"], c["id"], c["type"], c["question"], c["ok"],
                              c["reason"], c["status"], c["answer"],
                              Jsonb({k: v for k, v in c.items() if k not in (
                                  "config", "id", "type", "question", "ok", "reason", "status",
                                  "answer")})))
    return file, run_id
