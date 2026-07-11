# J_buddy — your personal job-hunting assistant

J_buddy is a smart assistant for finding a job. You give it your CV once, and from that
moment it works for you around the clock: it figures out what roles suit you, goes out and
finds real job openings, scores every one of them against *your* profile, and lets you
simply talk to it — "find me a machine-learning internship in Dhaka", "what am I missing
for this job?", "write me a cover letter" — like chatting with a career coach who has
actually read your CV.

---

## Description

Imagine hiring a tireless personal recruiter. Here's what they'd do for you — and what
J_buddy actually does:

1. **It reads your CV — properly.**
   You upload your CV (PDF or Word). An AI reads it the way a human would and organizes it
   into skills, work experience, projects, education, and certifications. No forms to fill.

2. **It decides what to search for — so you don't have to.**
   Based on your CV, it writes its own list of job searches ("Python backend developer",
   "ML intern", …), ranked by how well they fit you. You never have to guess the right
   keywords. If you search for something yourself, it pays attention — your searches teach
   it what you actually want, and when enough of them pile up it rethinks its whole list.

3. **It goes out and fetches real jobs.**
   A background helper takes each search and pulls in real, live job listings from the
   internet (via a job-search service), storing everything it finds — as many as the
   source allows, not just the first page.

4. **It scores every job against *you*.**
   Each job gets a **fit score from 0 to 100**. Half the score comes from hard evidence —
   how many of your actual skills and past roles literally appear in the job posting. The
   other half comes from meaning — how similar the job as a whole is to your profile, even
   when the wording differs. Every score comes with a human-readable reason
   ("matches 6 of your skills including Python, FastAPI…").

5. **It serves you a feed of suggestions.**
   Open the suggestions feed and you get jobs sorted best-fit-first, ten per page. When
   you've seen them all, one tap on "refresh" sends the recruiter out hunting again.

6. **You can just talk to it.**
   The chat assistant knows your CV and answers grounded in it. It can search live jobs
   mid-conversation, recall jobs you discussed earlier, tell you your fit for a specific
   role, and — importantly — it is instructed **never to invent skills or experience you
   don't have**. If your CV doesn't support a claim, it says so.

7. **It helps you prepare, not just apply.**
   - **Gap analysis** — "what do I lack for this job?" → a clear list of requirements you
     already meet and ones you don't.
   - **Learning roadmap** — a step-by-step preparation plan grouped into phases with
     timeframes ("Weeks 1–2: …"), deliberately **excluding things you already know**. Each
     goal can be ticked off as *not started / in progress / completed*.
   - **Cover letters** — drafted for a specific job, using only experience that's really
     on your CV. You can refine everything in chat ("make it shorter", "add Docker") and
     it updates the same document instead of creating a mess of copies.

8. **It keeps you organized with a job board.**
   Every job you seriously engage with lands on a personal **kanban board** — four
   columns: **saved → applied → accepted / rejected** — like sticky notes you move across
   a whiteboard. Jobs you merely *look at* don't clutter it; jobs you commit to (select in
   chat, or generate a roadmap/cover letter for) are saved automatically, and you can save
   any job yourself. Jobs on your board are **never thrown away**, even if the original
   posting disappears from the internet.

9. **It cleans up after itself.**
   Once a day it discards listings that haven't been seen for a week (they're probably
   filled or expired) and re-runs the searches that found them, so the pool stays fresh —
   while everything on your board stays safe.

---

## What you can ask the chat assistant

| You say… | It does… |
|---|---|
| "What roles fit my background?" | Answers from your actual CV — no flattery, no inventions. |
| "Find me an ML intern role in Dhaka, remote if possible." | Searches live listings and shows them as selectable cards. |
| "What's my fit for this job?" | Gives the 0–100 score and the reason. |
| "What do I lack for this job?" | Runs a gap analysis: matched skills vs. missing ones. |
| "Build me a roadmap to become an AI engineer." | Creates a phased learning plan that skips what you already know. |
| "Draft a cover letter for this job." | Writes one using only CV-supported facts. |
| "Make it shorter and mention my FastAPI project." | Revises the same letter — your edits and progress survive. |

The assistant also **remembers your conversation** — even something you discussed twenty
messages ago — without you repeating yourself, and you never need to manage chat IDs:
just keep talking and it continues your latest thread.

---

## How it works behind the scenes

Think of J_buddy as a small team:

- **The receptionist (the API)** — answers every request from the app: logins, CV
  uploads, the suggestions feed, the chat, the board. It never does slow work itself; it
  hands that to…
- **The back-office worker** — a second program running alongside, doing the heavy
  lifting: fetching hundreds of listings, rebuilding your suggestion pool, the nightly
  clean-up. That's why the feed stays snappy while big jobs happen in the background.
- **The long-term memory (a database)** — keeps everything permanent: your account, your
  parsed CV, every job, every conversation, roadmap, cover letter, and board card.
- **The "meaning" memory (a vector store)** — the clever part. Every CV section, job, and
  chat message is converted into a list of numbers (an *embedding*) that captures its
  meaning, so "similar in meaning" becomes "close together" — like plotting texts on a map
  where related things sit near each other. This is how a job can match your CV even when
  it uses completely different words.
- **The short-term shelf (a fast cache)** — your ranked suggestion pool lives here for
  quick page-by-page reading, and it doubles as the queue where the receptionist leaves
  tasks for the back-office worker.
- **The brains (AI models)** — one language model reads CVs, invents search queries, and
  powers the chat and its tools; a separate embedding model draws the "meaning map".

One principle runs through the design: **the AI is grounded**. The chat assistant works
from your real CV and real job data, uses tools to look things up instead of guessing, and
structured outputs (roadmaps, letters, gap reports) are generated into strict templates so
they stay honest and well-formed.

---

## The technology (for the curious)

| Piece | What it is | Role in J_buddy |
|---|---|---|
| **FastAPI** (Python) | Web framework | The receptionist — all endpoints |
| **PostgreSQL + pgvector** | Database + vector search | Long-term memory *and* the meaning map |
| **Redis (Upstash) + arq** | Cache + task queue | The short-term shelf and the worker's inbox |
| **Groq (Llama models)** | Language model API | CV parsing, query generation, the chat agent |
| **Jina embeddings** | Embedding model API | Turns text into "meaning coordinates" |
| **JSearch (RapidAPI)** | Job-listings API | The source of real job postings |
| **JWT auth** | Signed login tokens | Keeps every user's data private to them |

The deep technical documentation — every flow, table, background task, and the sharp
edges — lives in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Current status:** the backend — everything described above — is complete. The
`frontend/` folder is a placeholder; a web interface is the next step, so for now you talk
to the API directly (see below). Automated tests and database migrations are still on the
to-do list.

---

## Running it yourself

> This part is unavoidably technical — it's for whoever sets the project up.

**You need:** Python 3.13+, a PostgreSQL database with the `pgvector` extension (e.g.
Supabase), a Redis instance reachable over TCP (e.g. Upstash), and API keys for Groq,
Jina, and JSearch.

1. **Configure secrets** — create `backend/.env`:

   ```env
   DATABASE_URL=postgresql://...        # your Postgres connection string
   REDIS_URL=rediss://...               # Redis over TCP (not the REST endpoint)
   SECRET_KEY=any-long-random-string    # signs login tokens

   LLM_API_KEY=...                      # Groq API key
   LLM_MODEL=llama-3.3-70b-versatile    # parsing/structured tasks
   AGENT_MODEL=llama-3.3-70b-versatile  # chat agent (must support tool calling)

   EMBEDDING_API_KEY=...                # Jina API key
   EMBEDDING_MODEL=jina-embeddings-v3

   JSEARCH_API_KEYS=key1,key2           # one or more, rotated automatically
   jsearch_URL=https://jsearch.p.rapidapi.com/search
   ```

2. **Install and start** — two processes, both from `backend/`:

   ```bash
   cd backend
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt

   uvicorn main:app --reload                        # 1) the API (receptionist)
   arq app.task_manager.settings.WorkerSettings     # 2) the worker (back office)
   ```

   Tables are created automatically on first start.

3. **Try it** — open `http://localhost:8000/docs` for an interactive playground of every
   endpoint. The natural first walk-through:
   1. `POST /auth/register`, then `POST /auth/login` → you get a token
   2. `POST /cv/upload-cv` → upload your CV (everything else flows from this)
   3. wait a moment while the worker fetches jobs, then `GET /suggestions`
   4. `POST /agent/chat` → `{"message": "what roles fit my background?"}`
   5. `GET /board` → watch jobs you engage with appear on your board

---

## Feature map (quick reference)

| Area | Endpoints |
|---|---|
| Account | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| CV | `POST /cv/upload-cv`, `POST /cv/search` |
| Jobs | `POST /jobs/get_live_jobs`, `GET /jobs/{id}` (with your fit score) |
| Suggestions | `GET /suggestions?page=&count=`, `POST /suggestions/refresh` |
| Chat | `POST /agent/chat`, `GET /agent/conversations`, `GET /agent/conversations/{id}` |
| Roadmaps | `GET/POST(generate)/DELETE /agent/roadmaps…`, `PATCH/DELETE /agent/goals/{id}` |
| Cover letters | `GET/POST(generate)/PATCH/DELETE /agent/cover-letters…` |
| Board | `GET /board`, `POST /board/jobs`, `PATCH/DELETE /board/jobs/{job_id}` |

---
