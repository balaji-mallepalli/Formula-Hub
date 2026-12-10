# Formula Hub

[![CI](https://github.com/balaji-mallepalli/Formula-Hub/actions/workflows/ci.yml/badge.svg)](https://github.com/balaji-mallepalli/Formula-Hub/actions/workflows/ci.yml)

An unofficial Formula 1 fan site: race countdown, season calendar, standings, race results, and an
**AI assistant** that answers rules questions from the official FIA 2026 regulations
(with article citations) and results, standings and championship maths from live data.

Live at **https://formulahub.onrender.com** (free hosting: the first visit after a quiet spell
takes about a minute to wake the server).

## Features

- **Home**: next race weekend with a live countdown and the session schedule in your timezone
- **Calendar**: every round of a season; finished races link to their results
- **Standings**: drivers' and constructors' championships, with a points-through-the-season chart
  and, while a season is running, who can still mathematically win the title
- **Results**: for every race, five tabs
  - Classification: positions gained, gaps and fastest lap, with an AI-written race recap on
    top and the stewards' penalties below
  - Race events: the race lap by lap in plain English (Safety Car, investigations, penalties,
    track limits, pit stops, retirements), from the FIA race control messages (2023 onwards)
  - Tyre strategy: every driver's stints and pit stops
  - Race replay: lap-by-lap animated leaderboard with a live track map, gaps, tyres, pit stops
    and Safety Car / red flag periods (0.25×–4×)
  - Head-to-head: two drivers' fastest laps compared (speed, throttle, brake, gear, time gap)
    with a track map of who was faster where
- **Drivers and teams**: the grid of every season, and a page for each driver and team, with
  driver photos and team logos (loaded from formula1.com, never stored here)
  - Career: titles, starts, wins, podiums, poles and fastest laps (one small Jolpica request each)
  - Season: the points chart, a team-mate head-to-head (qualifying, race, points) and every race
    beside the team-mate's, even when a driver changed team mid-season
  - Titles come from `backend/app/data/champions.json`, built once by
    `python -m scripts.build_champions`; seasons that end later are looked up at runtime
- **Predictions**: pick each race's podium, pole and fastest lap before qualifying starts
  (up to 45 points a race), see everyone's picks once they lock, and a season leaderboard
- **Accounts**: sign up with email and password (bcrypt, 24 h JWT) or with Google; pick a
  favourite driver and team to follow on the home page and highlight in the standings
- **Ask AI**: a floating chat button on every page; Gemini with tools (falls back to the
  lighter `GEMINI_BACKUP_MODEL` when `CHAT_MODEL` is busy or out of quota)
  - `search_regulations`: RAG over the FIA 2026 F1 Regulations (Sections A–C)
  - `get_driver_standings`, `get_constructor_standings`, `get_race_results`, `get_season_calendar`
  - signed-in users' chats are saved to their account, with a history to reopen them
- **Race recaps**: three short paragraphs per race, written once from a fact sheet of our own
  data (`backend/app/race_recap.py`) and saved in Postgres. The writer tries `CHAT_MODEL`, then
  the lighter `GEMINI_BACKUP_MODEL`, then, if `OPENROUTER_API_KEY` is set, a free model on
  [OpenRouter](https://openrouter.ai) (NVIDIA Nemotron 3 Ultra by default). `RECAP_DAILY_LIMIT`
  caps new recaps a day

## How the AI part works

```
FIA PDFs ─▶ PyMuPDF text ─▶ split by article ─▶ Gemini embeddings ─▶ Postgres + pgvector
Question ─▶ Gemini decides which tools to call ─┬─ search_regulations: hybrid search
                                                │  (vector + full-text, merged with RRF)
                                                └─ data tools: Jolpica F1 API (cached)
          ─▶ answer streamed to the browser (Server-Sent Events) with [B1.6.4]-style citations
```

## Tech stack

| Part | Tech |
|---|---|
| Backend | FastAPI, httpx, psycopg 3, PyMuPDF |
| AI | Google Gemini (`google-genai`): chat with function calling, `gemini-embedding-001` |
| Database | PostgreSQL 17 + pgvector (Docker) |
| Frontend | React 19, Vite, Tailwind CSS v4, React Router, react-markdown |
| Data | [Jolpica F1 API](https://github.com/jolpica/jolpica-f1) (Ergast successor) for results and standings, [OpenF1](https://openf1.org) for laps, tyres, telemetry and positions (2023 onwards, cached on disk), FIA regulations |

## Running it locally

Requirements: Python 3.11+, Node 20+, Docker Desktop, and a free
[Gemini API key](https://aistudio.google.com/apikey).

```bash
# 1. Database
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # then put your GEMINI_API_KEY in .env
```

Accounts, predictions and saved chats use the same Postgres database. `SECRET_KEY`
in `.env` signs the sign-in tokens; leave it empty locally and one is generated
into `backend/cache/secret_key`.

Download the three regulation PDFs listed in `backend/data/regulations/regulations.json`
into that folder, named as in its `file` fields (`A_general.pdf`, `B_sporting.pdf`,
`C_technical.pdf`), then:

```bash
python -m scripts.ingest          # ~15 min on the free tier (embedding rate limit)
python -m scripts.eval_retrieval  # optional: checks search finds the right articles
uvicorn app.main:app --port 8000

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

## Running the tests

The tests run offline: Jolpica and OpenF1 are replaced by small hand-written
responses, and they need no Gemini key. The account, prediction and chat tests use
a separate `f1hub_test` database on the Docker Postgres, and are skipped when it
isn't running (set `REQUIRE_DB=1` to make that a failure, as CI does). GitHub Actions
runs them with a Postgres service, plus both linters and the production build, on
every push.

```bash
cd backend
pip install -r requirements-dev.txt
ruff check .
pytest                            # replay, head-to-head, results, accounts, predictions, chats

cd frontend
npm test                          # colour pairs, lap times, dates, tyres, picks
```

## Deploying (Render + Neon, both free)

The `Dockerfile` builds one image: FastAPI serves the API and the built React site.
Render builds it from GitHub on every push to `main` (`render.yaml`), and the
database is [Neon](https://neon.tech) (Postgres with pgvector).

1. **Neon**: create a free project (a region near Render's, e.g. Singapore) and copy
   its connection string.
2. **Copy the rulebook** from your local database (no re-ingest needed):

   ```powershell
   cd backend
   $env:TARGET_DATABASE_URL = "<Neon connection string>"
   .venv\Scripts\python.exe -m scripts.copy_rulebook
   ```

3. **Render**: New → Blueprint → this repository. Fill in `GEMINI_API_KEY`,
   `DATABASE_URL` (Neon's string) and `SECRET_KEY` (32+ random characters:
   `python -c "import secrets; print(secrets.token_urlsafe(32))"`). Optional:
   `OPENROUTER_API_KEY`, a backup writer for race recaps when Gemini is busy.

### Sign in with Google (optional)

1. In [Google Cloud Console](https://console.cloud.google.com/apis/credentials), set up the
   OAuth consent screen (External; app name Formula Hub), then Create credentials → OAuth client
   ID → Web application.
2. Under **Authorised JavaScript origins** add `http://localhost:5173` (dev),
   `http://localhost:8000` and your Render URL. No redirect URIs are needed: Google's
   sign-in popup hands the browser an access token, and the backend asks Google whether
   it was issued to this client ID before signing anyone in.
3. Put the client ID in `GOOGLE_CLIENT_ID`, in `backend/.env` and on Render. Without it
   the Google button is hidden.

A Google sign-in with the email of an existing account signs in to that account (Google
has verified the email); otherwise it makes a new one.

On the free plan the service sleeps after 15 minutes without visitors, so the first
visit after that takes 30–60 s. Ask AI allows each visitor 8 questions per 10 minutes
and the whole site `CHAT_DAILY_LIMIT` a day, so a public demo can't use up the
Gemini quota.

To try the image locally (against the Docker database):

```powershell
docker build -t f1hub .
docker run --rm -p 8000:8000 --env-file backend/.env -e SECRET_KEY=<32+ characters> `
  -e DATABASE_URL=postgresql://f1hub:f1hub@host.docker.internal:5433/f1hub f1hub
```

## Notes

- Race data comes from [Jolpica](https://github.com/jolpica/jolpica-f1), which allows
  about 500 requests an hour from one address (shared with other apps on Render's free
  plan). Answers are kept in Postgres (`jolpica_cache`), finished seasons for 30 days, so
  restarts don't refetch them; if Jolpica refuses, the last copy is shown instead.
- On the Gemini free tier, a question needs 2–3 model calls, so answers can take
  30–60 s when asked in quick succession. After 75 s Ask AI gives up with a message
  instead of waiting longer.
- Answers can still be wrong; every rule is cited so you can check the official PDF.
