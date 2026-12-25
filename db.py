"""db.py - the memory of the app. Every user, job and file lives in one database."""
import os

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

try:
    from extra import TABLES as EXTRA_TABLES   # some projects need more tables
except ImportError:
    EXTRA_TABLES = ""

# a "pool" is a few open phone lines to the database, shared by everybody
pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=1,
                      max_size=int(os.getenv("DB_LINES") or 10),
                      kwargs={"row_factory": dict_row}, open=True)

TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id bigserial PRIMARY KEY,
    email text UNIQUE NOT NULL,
    password text NOT NULL,
    plan text NOT NULL DEFAULT 'free',
    stripe_customer text UNIQUE,
    created timestamptz NOT NULL DEFAULT now());

ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_interval text;       -- 'month' or 'year'
ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_price text;          -- the Stripe price id
ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_status text;         -- active, trialing, canceled...
ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_renews timestamptz;  -- next payment (or the end)
ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_cancels boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS sessions (
    token text PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    ends timestamptz NOT NULL);

CREATE TABLE IF NOT EXISTS jobs (
    id bigserial PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    action text NOT NULL,
    inputs jsonb NOT NULL,
    status text NOT NULL DEFAULT 'waiting',
    result jsonb,
    error text,
    urgent boolean NOT NULL DEFAULT false,
    tries int NOT NULL DEFAULT 0,
    beat timestamptz,
    created timestamptz NOT NULL DEFAULT now(),
    finished timestamptz);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs (urgent DESC, id) WHERE status = 'waiting';
CREATE INDEX IF NOT EXISTS jobs_user ON jobs (user_id, created);

CREATE TABLE IF NOT EXISTS files (
    id bigserial PRIMARY KEY,
    job_id bigint NOT NULL REFERENCES jobs ON DELETE CASCADE,
    side text NOT NULL,
    field text NOT NULL,
    name text NOT NULL,
    data bytea NOT NULL);
CREATE INDEX IF NOT EXISTS files_job ON files (job_id);

-- the AI money diary (costs.py): only numbers, never the question or the answer
CREATE TABLE IF NOT EXISTS ai_usage (
    id bigserial PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    feature text NOT NULL,
    model text NOT NULL,
    user_id bigint REFERENCES users ON DELETE SET NULL,
    job_id bigint,
    tokens_in int NOT NULL DEFAULT 0,
    tokens_out int NOT NULL DEFAULT 0,
    cost_reported numeric(14, 8),
    cost_estimated numeric(14, 8),
    ms int NOT NULL DEFAULT 0,
    ok boolean NOT NULL DEFAULT true);
CREATE INDEX IF NOT EXISTS ai_usage_at ON ai_usage (at);
CREATE INDEX IF NOT EXISTS ai_usage_user ON ai_usage (user_id, at);
CREATE TABLE IF NOT EXISTS ai_prices (
    model text PRIMARY KEY,
    usd_in_per_million numeric(12, 6) NOT NULL,
    usd_out_per_million numeric(12, 6) NOT NULL,
    source text NOT NULL DEFAULT 'typed by hand',
    updated timestamptz NOT NULL DEFAULT now());

CREATE TABLE IF NOT EXISTS hits (who text NOT NULL, at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS hits_who ON hits (who, at);
"""


def many(sql, *values):
    """Ask a question. Get a list of rows."""
    with pool.connection() as line:
        return line.execute(sql, values).fetchall()


def one(sql, *values):
    """Ask a question. Get one row, or None."""
    with pool.connection() as line:
        return line.execute(sql, values).fetchone()


def do(sql, *values):
    """Change something. Get back how many rows changed."""
    with pool.connection() as line:
        return line.execute(sql, values).rowcount


def setup():
    """Make the tables if they are not there yet."""
    with pool.connection() as line:
        line.execute("SELECT pg_advisory_xact_lock(1)")   # one at a time, please
        for command in (TABLES + EXTRA_TABLES).split(";"):
            if command.strip():
                line.execute(command)
