# LumiLearn

LumiLearn turns course material into multiple-choice quizzes and spaced-repetition practice cards,
and lets students ask an AI tutor questions that are answered from their own documents, with the
page and quote it used.

- Live application: https://lumilearn.syskko.com
- Repository: https://github.com/Divsupport/lumilearn

![Demo](docs/demo.gif)

## Product overview

A student uploads a course (PDF, Word, PowerPoint, Excel, plain text or a web page). LumiLearn
extracts the text page by page, generates a quiz, keeps every question as a practice card, and
brings difficult cards back sooner. The tutor, Lumi, answers questions about the uploaded
documents and cites the document, page and exact words it relied on. Lumi also reads a short
summary of the student's recent scores and mistakes so its help is personal.

The product has a free plan with daily limits and a paid Premium plan (monthly or annual) billed
through Stripe.

## Problem statement

Students re-read notes instead of testing themselves, although retrieval practice and spaced
repetition are more effective. Writing good practice questions takes time. General-purpose
chatbots can explain a topic, but they do not know the student's own course and they can state
wrong facts with confidence, with no way to check them.

## Solution

- Generate quiz questions directly from the student's material, each with an explanation and a
  supporting quote from the course.
- Turn answered questions into practice cards scheduled with a Leitner box system.
- Answer questions with retrieval-augmented generation (RAG) over the student's documents, and
  verify every citation in code before showing it as a source.
- Say clearly when the documents do not contain the answer. When general-knowledge answers are
  enabled (`TUTOR_GENERAL_KNOWLEDGE=on`), label them as such.

## Core features

- Upload of PDF, DOCX, PPTX, XLSX, OpenDocument, EPUB, RTF, TXT, Markdown, CSV, JSON and HTML
  documents, read page by page.
- Quiz generation with structured AI output (question, four options, explanation, quote).
- Practice cards with Leitner boxes and due dates.
- Ask Lumi: a RAG tutor with verified citations and per-user memory of recent activity.
- Accounts with email verification, a one-time email code at every login, optional Google
  sign-in, 30-minute idle logout and account deletion.
- Free plan limits, rewarded in-app ads for extra uses, and a shared daily cap for free users.
- Premium Monthly and Premium Annual subscriptions through Stripe Checkout, the Stripe customer
  portal and signed webhooks.
- Privacy settings: data export as JSON, email-tips consent toggle, cancellation and deletion links.
- Legal pages: terms, privacy, cookies, refunds and withdrawal, subscriptions, acceptable use and
  an AI disclaimer.
- AI cost tracking per feature and model, and an admin command-line tool.
- An evaluation suite for retrieval and answer quality.

## Technology stack

| Layer | Technology |
|---|---|
| Language | Python 3.12, managed with uv |
| Web server | Starlette and Uvicorn |
| Background jobs | A worker process that takes jobs from a PostgreSQL table (`FOR UPDATE SKIP LOCKED`) |
| Database | PostgreSQL 17 with psycopg 3 and psycopg-pool |
| Frontend | Plain HTML, CSS and JavaScript, GSAP for animation |
| LLM access | OpenAI-compatible client: OpenRouter in production, Ollama locally |
| Production model | `google/gemma-4-26b-a4b-it` via OpenRouter (`gemma4:12b` on Ollama locally) |
| Retrieval | scikit-learn TF-IDF and sentence-transformers `intfloat/multilingual-e5-small`, fused with reciprocal rank fusion |
| Structured output | Pydantic models and JSON schema response format |
| Document parsing | pypdf and the Python standard library (zip/XML and HTML parsers) |
| Payments | Stripe (Checkout, customer portal, webhooks) over its REST API |
| Email | SMTP (Gmail) for login codes and contact messages |
| Deployment | Docker Compose on a Hostinger VPS, Caddy as HTTPS reverse proxy |
| CI | GitHub Actions running pytest on every push |

## System architecture

```mermaid
flowchart LR
    B[Browser<br/>HTML, CSS, JS] -->|HTTPS| C[Caddy<br/>reverse proxy]
    C --> W[web<br/>Starlette + Uvicorn]
    W <-->|SQL| D[(PostgreSQL 17)]
    K[worker x N<br/>worker.py] <-->|jobs table| D
    K -->|LLM calls| O[OpenRouter]
    W -->|Checkout, portal| S[Stripe]
    S -->|signed webhook| W
    W -->|login codes| M[SMTP / Gmail]
    W -->|sign-in| G[Google Identity]
```

The web process handles pages, authentication, limits and payments. Slow work (reading
documents, generating quizzes, answering questions) is stored as a job in PostgreSQL. Worker
processes take jobs with `FOR UPDATE SKIP LOCKED`, so several workers can run in parallel
(`WORKERS` in `.env`). The browser polls the job until it is done. A cleanup step in the worker
deletes old jobs, files and expired data.

## RAG architecture

```mermaid
flowchart TD
    U[Uploaded document] --> R[read_doc.py<br/>text per page]
    R --> P[(documents table<br/>pieces with page numbers)]
    Q[Student question] --> H[search.py hybrid search]
    P --> H
    H --> T1[TF-IDF ranking]
    H --> T2[e5-small embedding ranking]
    T1 --> F[Reciprocal rank fusion<br/>top 4 pieces]
    T2 --> F
    F --> L[tutor.py prompt<br/>pieces + student memory]
    L --> A[LLM structured answer<br/>text, kind, citations]
    A --> V[check_cites<br/>quote must exist word for word]
    V --> O1[grounded]
    V --> O2[unchecked]
    V --> O3[not in documents]
```

- Documents are split into pieces that keep their page number. A user's five most recent
  documents are searched together (`MAX_DOCS`).
- Hybrid search ranks pieces by keyword similarity (TF-IDF, unigrams and bigrams) and by meaning
  (multilingual e5-small embeddings computed on the server), then fuses both rankings with
  reciprocal rank fusion (k = 60).
- The model returns a Pydantic-validated answer with an answer type and citations. Code checks
  that each quoted sentence appears in the cited piece. An answer is shown as grounded only if
  at least one citation passes this check.

## Database design overview

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o{ jobs : creates
    jobs ||--o{ files : has
    users ||--o{ documents : uploads
    users ||--o{ cards : practises
    users ||--o{ answers : gives
    users ||--o{ scores : earns
    users ||--o| profiles : has
    users ||--o{ activity : logs
    users ||--o{ ai_usage : uses
    users ||--o{ messages : sends
```

| Table | Purpose |
|---|---|
| `users` | Email, password hash, plan, Stripe customer and subscription details |
| `sessions`, `codes` | Login sessions and one-time email codes |
| `jobs`, `files` | Job queue for the workers, with uploaded and generated files |
| `documents` | Extracted text pieces of each uploaded document |
| `cards`, `answers`, `scores` | Practice cards (Leitner box and due date), quiz answers and quiz scores |
| `profiles` | The short "About you" form |
| `activity`, `ads`, `limits`, `hits` | Activity log, rewarded ads, free-plan waits and rate limiting |
| `ai_usage`, `ai_prices` | Tokens and cost of every AI call, and model prices |
| `messages` | Contact form messages |

Tables are created and migrated at start-up with `CREATE TABLE IF NOT EXISTS` and
`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`. Personal data is linked to `users` with
`ON DELETE CASCADE`, so deleting an account deletes it. AI usage records and contact messages are
kept without the link (`ON DELETE SET NULL`).

## AI and LLM implementation

- `ai.py` wraps an OpenAI-compatible client. The same code talks to Ollama on a laptop and to
  OpenRouter in production, selected by `AI_ADDRESS`.
- `ask_form()` requests JSON that matches a Pydantic model (JSON schema response format where
  supported) and validates it before use.
- `quiz.py` generates one question per document piece: four options, the correct index, a short
  explanation and a supporting quote.
- `tutor.py` builds the tutor prompt from the retrieved pieces and a short memory of the student
  (first name, plan, recent scores, weak topics, recent mistakes and questions), then classifies
  the reply as grounded, unchecked, not in documents, about the student or small talk.
- `costs.py` records the feature, model, tokens and reported or estimated cost of every call.
  `admin.py costs` prints a report.

## Evaluation methodology

`evals/` contains a repeatable test of retrieval and answers on a fixed dataset of 42 questions
over two documents: 23 answerable, 7 unanswerable, 7 misleading and 5 off-topic.

- Part 1, retrieval (no AI cost): precision, recall, hit@1 and MRR for each search mode and
  number of pieces.
- Part 2, answers: code-based checks for correct behaviour, abstention, unsupported answers and
  citation accuracy, plus an LLM judge for faithfulness, answer relevance and context relevance
  (reported separately as AI-judged).
- Every run is saved as JSON in `evals/results/` with the dataset hash, model and settings.

Retrieval results (run on 25 December 2026, 42 questions, 9 pieces):

| Search setting | Precision | Recall | Hit@1 | MRR | Time per query |
|---|---|---|---|---|---|
| hybrid, 4 pieces (used by the app) | 0.26 | 1.00 | 1.00 | 1.00 | 3.9 ms |
| keywords only, 4 pieces | 0.26 | 1.00 | 1.00 | 1.00 | 0.2 ms |
| embeddings only, 4 pieces | 0.26 | 1.00 | 0.93 | 0.97 | 3.7 ms |

Answer results (production run on the server with OpenRouter, 42 questions):

| Metric | Result |
|---|---|
| Correct behaviour (code check) | 100% |
| Unsupported answers (code check) | 0% |
| Faithfulness (AI-judged) | 97% |
| Answer relevance (AI-judged) | 99% |
| Context relevance (AI-judged, earlier judge prompt) | 80% |
| Cost of the run | $0.0127 |

The dataset is small and the documents are short, so these numbers show that the pipeline works
as designed. They are not a benchmark. Low precision is expected: each question has one relevant
piece and the search returns four.

Run it:

```bash
uv run python -m evals.run                  # on a laptop
docker compose exec web uv run --no-sync python -m evals.run   # on the server
uv run python -m evals.run --answers ""     # retrieval only, no AI cost
```

## Screenshots

| Pricing | Privacy policy |
|---|---|
| ![Pricing page](docs/screenshots/pricing.png) | ![Privacy policy](docs/screenshots/privacy.png) |

## Installation instructions

Requirements: Docker Desktop, and Ollama for a local model (or an OpenRouter key).

```bash
git clone https://github.com/Divsupport/lumilearn.git
cd lumilearn
cp .env.example .env
ollama pull gemma4:12b
```

## Environment configuration

All settings are read from `.env`. `.env.example` lists every variable with comments. Never
commit `.env`.

| Group | Variables |
|---|---|
| AI | `AI_ADDRESS`, `AI_KEY`, `AI_MODEL`, `TUTOR_GENERAL_KNOWLEDGE`, `EVAL_JUDGE_MODEL` |
| App | `PORT`, `SITE_URL`, `DB_PASSWORD`, `DATABASE_URL` (set by Compose), `DB_LINES` |
| Workers | `WORKERS`, `JOBS_AT_ONCE`, `PRETEND_SECONDS` |
| Limits | `FREE_UPLOADS_PER_DAY`, `FREE_QUESTIONS_PER_DAY`, `ALL_PER_DAY`, `MAX_MB_FREE`, `MAX_MB_PRO`, `FREE_MAX_QUESTIONS`, `PRO_MAX_QUESTIONS`, `MAX_DOCS`, `SIGNUPS_PER_HOUR`, `IDLE_MINUTES`, `KEEP_DAYS`, `WAIT_HOURS` |
| Ads and offers | `ADS_PER_UPLOAD`, `AD_UPLOADS_PER_DAY`, `ADS_PER_QUESTION`, `AD_QUESTIONS_PER_DAY`, `AD_SECONDS`, `OFFER_HOURS`, `INTRO_PRICE_CENTS` |
| Stripe | `STRIPE_KEY`, `STRIPE_PRICE`, `STRIPE_PRICE_YEAR`, `STRIPE_WEBHOOK_SECRET` |
| Email | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `OWNER_EMAIL` |
| Google sign-in | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` |

Empty Stripe, SMTP or Google values switch those features off. Without SMTP, login codes are
printed in the web logs.

## Running locally

```bash
docker compose up --build
```

Open http://localhost:8001. The database, web server and worker start together. To run more
workers, set `WORKERS` in `.env`.

## Testing instructions

```bash
uv sync
uv run pytest -q          # 31 tests in tests/test_checks.py
```

The tests cover document reading, search, citation checks, answer decisions, practice-card
scheduling, plan and subscription logic, and the evaluation dataset. GitHub Actions runs them on
every push (`.github/workflows/test.yml`).

`tools/crowd.py` is a load test that simulates many users against a running instance in
pretend mode (`PRETEND_SECONDS`), so it makes no AI calls.

## Deployment instructions

The production server runs the same Docker Compose file behind Caddy, which provides HTTPS.

1. On the server, clone the repository into `/opt/lumilearn` and create `.env` with production
   values (`AI_ADDRESS=https://openrouter.ai/api/v1`, Stripe live keys, SMTP, `SITE_URL`).
2. Point Caddy at `127.0.0.1:${PORT}`.
3. Configure a Stripe webhook to `https://<your-domain>/api/stripe`.
4. After every push, run on the server:

```bash
cd /opt/lumilearn && bash update.sh
```

`update.sh` pulls the code, runs `backup.sh` (a database dump kept for 7 days), rebuilds and
restarts the containers, and waits until `/health` answers.

## Security and privacy

- Passwords are hashed with scrypt and a per-user salt. Every login requires a one-time code sent by email. Sessions end after
  30 minutes of inactivity.
- Rate limits on sign-up, login and codes. Free-plan limits are enforced on the server.
- Stripe webhooks are verified with the signing secret and handled idempotently. Card data never
  reaches the app.
- Users can only read their own documents and jobs.
- Only essential cookies (`session`, `g_state`). No analytics or advertising trackers.
- Automatic retention: original files 7 days, jobs and quiz answers 7 days, generated files
  1 day, backups 7 days.
- Users can export their data as JSON and delete their account from the app.
- Retrieval embeddings are computed on the server. The text needed for each AI task is sent to
  OpenRouter.
- The full policies are in `legal/` and served at `/legal`.

## Known limitations

- The legal pages contain placeholders (`[TO COMPLETE: ...]`) that the owner must fill in, and
  they are only available in English.
- Scanned PDFs without a text layer are not supported (no OCR).
- Retrieval and keyword search are tuned for English stop words, and the evaluation dataset is
  small.
- AI-generated questions and answers can be wrong. Citations are checked, but general-knowledge
  answers are not.
- Jobs are polled by the browser rather than pushed.

## Future development

- French translation of the interface and legal documents.
- OCR for scanned documents.
- A larger evaluation dataset and an evaluation dashboard.
- Renewal reminder emails before annual renewals.
- Push updates for finished jobs.
