# Public Tender Radar

A small, self-hosted pipeline that watches Spain's public procurement feed
(PLACSP), filters new tenders against a configurable profile, scores the
survivors with a **local LLM**, and pushes a ranked daily digest to Telegram.

The design goal is a cheap, auditable funnel: spend deterministic, near-zero-cost
filters first and only invoke the language model on the handful of tenders that
survive. Everything runs on a single machine with no paid API calls.

## Why it exists

The official PLACSP ATOM feed publishes thousands of contract notices, but most
are irrelevant to any given profile (wrong sector, wrong budget, wrong region,
already closed). Reviewing them by hand is not realistic. This radar turns that
firehose into a short, scored shortlist delivered once a day.

## How it works

```
PLACSP ATOM feed
      │  download (paginated)
      ▼
  parse CODICE/XML  ──►  SQLite (dedup by expediente)
      │
      ▼
  deterministic funnel
   ├─ open & in deadline window
   ├─ CPV family match
   ├─ budget range
   └─ territory (non-excluding)
      │  (only survivors continue)
      ▼
  local LLM scoring (Ollama + Qwen3)
      │  0–10 fit score + one-line rationale + risk flags
      ▼
  ranked Telegram digest   +   per-run audit row
```

1. **Ingest.** Download N pages of the PLACSP ATOM feed and parse each CODICE
   entry into a flat record (title, body, status, budget, CPV codes, NUTS
   location, deadline, document URLs).
2. **Persist & dedup.** Upsert into SQLite keyed by `expediente`
   (`ContractFolderID`); the most recently updated version of a notice wins.
   This makes the whole pipeline **idempotent and resumable** — re-running never
   creates duplicates and only newly-seen notices flow downstream.
3. **Deterministic funnel.** Cheap boolean filters (deadline, CPV family,
   budget band, territory) discard the bulk of notices before any model runs.
4. **Local LLM scoring.** Each surviving candidate is evaluated by a local
   model (Ollama serving Qwen3) against a configurable capability profile. The
   model returns a strict JSON object: a 0–10 fit score, a one-sentence
   rationale, and a list of risk flags. JSON mode plus low temperature keep the
   output parseable.
5. **Notify.** A ranked summary is sent to Telegram, chunked to respect the
   message-size limit and HTML-escaped.
6. **Audit.** Every run writes one row to an `ejecuciones` table recording how
   many notices were read, how many were new, and how many survived each stage
   of the funnel — a built-in observability trail.

## Project structure

| File | Responsibility |
|------|----------------|
| `main.py` | Orchestration: download → store → filter → score → notify → log |
| `placsp.py` | Download and parse the PLACSP ATOM/CODICE feed |
| `filtros.py` | Deterministic funnel filters (deadline, CPV, budget, territory) |
| `llm_local.py` | Local LLM evaluation via Ollama, with strict JSON parsing |
| `telegram_send.py` | Format and send the digest, with safe message chunking |
| `db.py` | SQLite schema and persistence (tenders + per-run audit) |
| `config.py` | All tunable parameters (the only file you normally edit) |
| `backtest.py` | Score the historical corpus offline to calibrate the profile |
| `explorar_feed.py` | One-off helper to inspect the raw feed structure |

## Configuration

All tunables live in `config.py`: the CPV families of interest, the budget
band, the minimum days left to submit, and the territory codes. The scoring
profile lives in a separate Markdown file so it can be edited without touching
code (see `perfil_capacidades.example.md`).

Secrets are read from environment variables, never hard-coded. Copy
`.env.example` to `.env` and fill in:

- `RADAR_TELEGRAM_TOKEN` — Telegram bot token (from @BotFather)
- `RADAR_TELEGRAM_CHAT_ID` — destination chat/channel ID

## Setup

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Install and run Ollama, then pull the model
ollama pull qwen3:8b

# 3. Configure the scoring profile and secrets
cp perfil_capacidades.example.md perfil_capacidades.md   # then edit it
cp .env.example .env                                     # then fill it in

# 4. Run once
python main.py
```

To schedule a daily run, wire `main.py` into cron or any scheduler with the
two environment variables exported.

### Calibrating with the backtest

`backtest.py` scores tenders already stored in the database against the current
profile **without** hitting the network or sending anything to Telegram. It is
resumable: stop it with Ctrl+C and it picks up where it left off. Use it to
tune the profile and filters before relying on the live digest.

## Technical stack

- **Python** (standard library + `requests`, `lxml`)
- **SQLite** for storage, deduplication and the audit trail
- **Ollama + Qwen3** for local, no-cost LLM scoring
- **Telegram Bot API** for delivery
- **PLACSP** ATOM/CODICE feed as the data source

## Design notes

- **Cost discipline:** deterministic filters run before the model, so the LLM
  only sees a small, relevant subset.
- **Idempotency:** keyed upserts make every run safe to repeat.
- **Observability:** the per-run audit table turns each execution into a
  traceable record of how the funnel behaved.
- **Privacy:** runs entirely on local infrastructure; no tender data leaves the
  machine and no third-party AI API is involved.

## License

MIT — see [LICENSE](LICENSE).
