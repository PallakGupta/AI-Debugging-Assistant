# AI Debugging Assistant

Paste a traceback, code snippet or description of a bug. The assistant explains the likely cause, proposes a change and suggests a test. You can compare revisions, ask follow-up questions and record whether the fix worked.

![A debugging session showing a proposed invoice calculation and its arithmetic check](docs/images/session.png)

The screenshots use sample data. The application runs locally and sends analysis requests to Gemini.

## How project memory works

Suppose an earlier suggestion converted a price with `int(price)`. It worked for whole numbers, but failed for `"150.75"`. Marking that suggestion as failed excludes that session from feedback-aware retrieval. The assistant shows which earlier sessions supplied context and how many suggestions it skipped. A model can still independently generate a similar answer.

| Mode | Prior sessions supplied to Gemini |
| --- | --- |
| Memory off | None |
| Similarity | Up to three eligible matches by cosine similarity |
| Feedback | Excludes reported failures and gives a small ranking bonus to reported successes with the same exception type |

The retriever starts with the 20 most recent sessions in the selected project. It filters by language and known exception type, removes duplicates and compares the current problem with stored summary embeddings. It uses a 0.65 cosine threshold and a 0.05 feedback bonus. PostgreSQL stores 768-dimensional vectors. Turning memory off still saves the current analysis.

## Architecture

```mermaid
flowchart TD
    UI[Browser workspace] --> API[FastAPI and JWT authentication]
    API --> Access[Project ownership check]
    Access --> Service[Analysis and follow-up services]
    Access --> Insights[Project insights and CSV]
    Service --> Search[Retrieval and feedback ranking]
    Search <--> DB[(PostgreSQL)]
    Search <--> Emb[Gemini embeddings]
    Search --> Prompt[Prompt with selected cases]
    Prompt --> AI[Gemini generation]
    AI --> Service
    Service --> DB
    DB --> Insights
    Service --> Check[Static Python checks]
    Check --> UI
    Insights --> UI
```

## Run locally on Windows

Use Python 3.13, Git, Docker Desktop with Linux containers, and a Gemini API key. Run the commands from the repository root in PowerShell.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

For a **fresh installation**, generate two independent values locally.

```powershell
python -c "import secrets; print(secrets.token_hex(32)); print(secrets.token_hex(32))"
```

Use the first for `SECRET_KEY` and the second for both password placeholders in `.env`. Set `GEMINI_API_KEY` and select a generation model available to your account. The example model was used in the pilot. Embeddings use `gemini-embedding-2`. The current settings schema also expects `CHROMA_DB_PATH` even though retrieval uses PostgreSQL.

For an **existing database**, keep the existing database URL and set `POSTGRES_PASSWORD` to the current PostgreSQL role password. The Compose setting initializes new volumes. Changing the file alone does not rotate an existing role password. Back up data before migrations. Check port 5432 is available before starting a new container.

```powershell
docker compose up -d postgres
docker compose exec postgres pg_isready -U postgres -d ai_debug_db
```

Once PostgreSQL accepts connections, run the following commands.

```powershell
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Open the [workspace](http://127.0.0.1:8000/app), [API docs](http://127.0.0.1:8000/docs) or [health endpoint](http://127.0.0.1:8000/health). Register and sign in. Select a project or use the quick-start workflow.

## Try an example

Paste the following into **What went wrong?** and choose **Find a fix**.

```text
Preserve decimal precision for the price.

def invoice(price, quantity):
    return price * quantity + 100

print(invoice("150.75", 3))
TypeError: can only concatenate str (not "int") to str
```

The calculation should give 552.25. Open **Compare changes** to review the detected source and proposed fix. Ask what happens if the price is negative. Rate the original suggestion after testing it yourself.

![Line comparison showing the original expression, Decimal conversion and potential input risks](docs/images/comparison.png)

## Tests and evaluation

```powershell
python -m unittest discover -s tests
python -m scripts.benchmark_debugging
```

The second command runs an offline simulation with fixed responses. For an optional live invoice trial use `python -m scripts.benchmark_debugging --live --cases 1`. Live requests may incur charges. The benchmark writes separate reports under `DebuggingBenchmarks` in your home directory.

### Six-task live pilot

The pilot used Gemini 3.5 Flash Lite, Gemini Embedding 2 and seed 118. Each mode received the same six synthetic Python arithmetic tasks with three predefined examples per task.

| Mode | Tasks passing all three static checks | Unchecked tasks | Median time |
| --- | ---: | ---: | ---: |
| Memory off | 5/6 | 1 | 1.009 s |
| Similarity | 5/6 | 1 | 1.387 s |
| Feedback | 6/6 | 0 | 1.329 s |

No checked example failed. The verifier could not assess two proposals for the same gross-amount task. Similarity supplied failed advice on six tasks. Feedback excluded it on all six by design. The small synthetic sample and a single run per mode cannot establish higher accuracy. Times cover retrieval and generation, excluding initial indexing and the UI.

## Limits and data handling

- The checker interprets a restricted set of arithmetic expressions. It never runs generated programs. Unsupported cases remain unchecked. Review suggested tests against the actual requirements.
- The comparison tool shows line changes and heuristic Python warnings. It can miss regressions. Check the selected snippet before relying on a comparison.
- Remove secrets and personal data before submitting. The app saves session details and conversations. Gemini may receive code, logs, recent exchanges and selected prior suggestions. Keep credentials in an ignored local `.env`.
- **Insights** reports user feedback among rated fixes only. Its CSV excludes raw code, traces, chat and account identifiers. Review exports before sharing.
- This is a local research prototype. Use a dedicated database role and review access, retention and deployment settings before hosting it for other people.
