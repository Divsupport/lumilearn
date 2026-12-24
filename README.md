# LumiLearn ✨
Turns a course PDF into a quiz that remembers your mistakes and shows the page.

Live: https://lumilearn.YOUR-DOMAIN.com

![demo](docs/demo.gif)

> AI can be wrong. Check the page.

## Results
| Version | Score | Seconds per answer |
|---|---|---|
| Simple robot, no AI | — | — |
| AI, first try | — | — |
| AI, after my changes | 8/8 good questions | 2.9 |

## How it is built
Web page -> front desk (Starlette) -> database (PostgreSQL) <- workers -> AI.
Slow work waits in a line in the database, so many people can use the app together.
More people? Start more workers. Payments use Stripe.

Crowd test: ___ people pressed the button together, ___ errors.

## Run it
1. Install Docker Desktop and Ollama. Run `ollama pull gemma4:12b`
2. `cp .env.example .env`
3. `docker compose up --build` and open http://localhost:8001

## What does not work yet
## Data and licences