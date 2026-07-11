# J_buddy — Architecture

A job-matching backend. A user uploads a CV; the system parses it, derives job-search
queries from it, fetches matching listings from a job board, and keeps both the CV and the
jobs as embeddings so they can be matched semantically. On top of that sit a ranked,
paginated suggestions feed, a tool-calling career-assistant chatbot (live search, gap
analysis, roadmaps, cover letters), and a kanban board that tracks the jobs a user is
actually pursuing.

**Core principle: query generation is never user-triggered.** The system decides when to
(re)generate a user's queries. Users can read their queries, never create them.

---

## Processes

Two processes must run:

```bash
cd backend
uvicorn main:app --reload                        # API
arq app.task_manager.settings.WorkerSettings     # background worker
```

| Process | Responsibility |
|---|---|
| **API** (uvicorn) | HTTP endpoints. Creates the arq pool in `lifespan` and runs `create_db_and_tables()`. |
| **Worker** (arq) | Long-running work: fetching jobs, regenerating queries, daily eviction. |

## External services

| Service | Use | Client |
|---|---|---|
| Postgres + `pgvector` | Relational store + vector store | `app/core/database.py` |
| Groq | Chat LLM — CV parsing, query generation | `get_chat()` in `app/core/llm.py` |
| Jina | Embeddings (`retrieval.passage` / `retrieval.query`) | `get_embeddings()` in `app/core/llm.py` |
| JSearch (RapidAPI) | Job listings | `app/jobs/providers/jsearch.py` |
| Upstash Redis | arq queue (**TCP** `rediss://`, not the REST API) | `REDIS_URL` |

> Postgres runs behind Supabase's PgBouncer, which does not support server-side prepared
> statements. The engine sets `prepare_threshold=None` for this reason. The arq pool and
> PGVector both reuse this engine.

---

## Data model

| Table | Notes |
|---|---|
| `users` | `id` is a UUID **string**. |
| `resumes` + `resume_skills` / `_education` / `_experience` / `_projects` / `_certifications` | One resume per user (`user_id` unique). Sections are separate rows so each can be embedded independently. |
| `jobs` | Upserted on `external_id` (the provider's `job_id`, unique). Provider fields are `JSONB`, so any shape survives. `updated_at` drives eviction. |
| `cv_queries` | Search queries. `source` is `"ai"` or `"user"`; `reason` is free-text prose. `priority` 1 = best fit. Unique on `(user_id, query)` — one row per query text per user. `updated_at` is bumped on re-search. |
| `query_job_trace` | Provenance: which query surfaced which job. Unique on `(query_id, job_id)`. **Both FKs are `ON DELETE CASCADE`.** Written by *both* the worker and the manual-search route. |
| `agent_conversations` | One chat thread per row. `user_id` FK, optional `job_id` (the job in focus). `updated_at` drives the newest-first listing. |
| `agent_messages` | Ordered turns in a conversation (`conversation_id` FK, **`ON DELETE CASCADE`**). `role` = user/assistant/tool/system. Optional JSONB `tool_calls` and `artifact` (the roadmap/cover-letter/gap dict produced that turn). |
| `agent_roadmaps` + `agent_roadmap_goals` | A persisted preparation roadmap (`target_role`, `summary`, `description`, optional `job_id`) and its ordered goals. One per conversation — or per job for direct generation — updated in place on refinement. Goal children carry `phase`/`phase_order`/`order_in_phase` and a user-managed `status`; goal FK is **`ON DELETE CASCADE`**. |
| `agent_cover_letters` | A persisted cover letter (optional `job_id`), one evolving draft per conversation — or per job for direct generation. `recipient`/`subject`/`body`, editable via PATCH. |
| `saved_jobs` | Kanban board: one row per `(user_id, job_id)` (unique), `status` ∈ `saved`/`applied`/`accepted`/`rejected`. Jobs on any board are **never evicted**. `job_id` FK is `ON DELETE CASCADE`. |

### Vector collections

Both live in `langchain_pg_embedding`, partitioned by `collection_name`:

| Collection | Contents | Document id |
|---|---|---|
| `cv_sections` | One chunk per skill-group / experience / project / education / certification | the section row's `id` |
| `jobs` | One chunk per job (title + company + location + description + qualifications + responsibilities) | the job's `id` |
| `chat_messages` | One chunk per user/assistant agent message, scoped to its conversation | the message's `id` |

Documents are keyed by id, so re-indexing upserts rather than duplicates.

---

## Flows

### 1. CV upload — `POST /cv/upload-cv`

```
extract text (PyMuPDF / python-docx)
  -> Groq with_structured_output -> ResumeSchema
  -> save_resume_to_db()            (upsert resume, replace section rows)
  -> index_resume_sections()        (embed sections into `cv_sections`)
  -> enqueue regenerate_queries_for_user   ← a new CV invalidates the old query set
```

Indexing failure is best-effort and does not fail the upload.

### 2. Login — `POST /auth/login`

Safety net. If the user **has a resume but zero queries**, enqueue
`regenerate_queries_for_user`. This heals any state where a CV exists but its queries
don't — a generation that failed mid-way, or data that predates the current pipeline. The
`total == 0` guard makes it self-limiting — once queries exist, later logins enqueue
nothing.

### 3. Job search — `POST /jobs/get_live_jobs` (authenticated)

```
getjobs()                     -> JSearch (num_pages=20, the provider max) -> upsert all Jobs
                                 -> one commit -> batch-embed (one Jina call per 50 jobs)
save_searched_query()         -> upsert a cv_queries row, source="user", priority=5
write_traces()                -> link those jobs to that query
should_regenerate()?          -> enqueue regenerate_queries_for_user
```

`getjobs` is fully synchronous (blocking `requests` + blocking embedding calls), so the
endpoint runs it via `asyncio.to_thread` to keep the event loop free. Every fetch path
(this endpoint, the agent tool, the worker) shares `JobSearchQuery`'s default
`num_pages=20` — JSearch's cap, ~10 listings/page — so a single query pulls as many jobs
as the provider allows. Indexing is **batched and best-effort**: documents are built
pre-commit, embedded in chunks of 50, and an embed failure never fails the fetch.

**Query dedup.** `save_searched_query` upserts on `(user_id, query)`. Re-searching the same
text reuses the row and bumps `updated_at`. Searching a query the AI generated **promotes**
that row to `source="user"`, `priority=5` — the user explicitly asked for it. Dedup is
exact-match on the stripped string, so `"Python Developer"` and `"python developer"` are
still distinct rows.

**Traces on manual search matter.** Without them the user's jobs would be orphaned in the
provenance graph, and eviction (below) would delete them after 7 days with nothing to
re-fetch. `write_traces` is shared by this route and the worker, and is idempotent.

**Regeneration trigger:** fires when the user's own searches exceed **50%** of their query
set *and* they have at least **4** queries. Regeneration deletes *all* the user's queries,
so the set returns to 100% `source="ai"` and the ratio resets — that's what stops promotion
from looping regeneration on every subsequent search.

### 4. Reading queries — `GET /queries`

Read-only, ordered by `priority`. There is deliberately **no** endpoint to trigger
generation.

### 5. Suggestions — `GET /suggestions?page=1&count=10`

A per-user ranked feed backed by **Redis** (the arq pool doubles as the client), read
through **stateless pagination** — pages never consume pool state.

**Fit score** (`app/suggestions/fitscorer.py`, pure, no LLM):
`fit = round(100 * (0.5 * keyword + 0.5 * semantic))`, 0–100.
- *keyword*: fraction of the CV's skills + past role titles found in the job text
  (case-insensitive, word-boundary). The matched terms drive the `reason` string.
- *semantic*: cosine relevance of the job to the CV, from one
  `similarity_search_with_relevance_scores` over the whole `jobs` collection
  (`POOL_SIZE = 200`, i.e. 20 pages at the default `count=10`).

**Redis layout** (all keys TTL **3 days**):

| Key | Type | Contents |
|---|---|---|
| `pool:{uid}` | ZSET | `job_id` → fit |
| `meta:{uid}` | HASH | `job_id` → `{fit, reason, matched}` |
| `job:{id}` | STRING | JSON payload (incl. `job_description`), **shared across all users** (memory win) |

**Pagination:** `GET` slices the ZSET by rank (`page`/`count`, default 10, best fit first)
— **non-destructive**, so re-reading a page returns the same jobs. The response carries
`total`, `total_pages`, `has_next`.

**Never empty when avoidable:** a missing pool (cold or invalidated) is built
**synchronously** in the request (`build_pool_rows` → `write_pool`) and page 1 is served
immediately. Only two cases return no jobs: no CV (`status:"no_cv"`) and a DB with nothing
to score yet (`status:"building"` — a `refill_suggestion_pool` job is enqueued and the
client retries).

**Payload hydration:** a shared `job:{id}` payload can expire independently of a user's
pool. `read_page` reports the gaps; the route hydrates them from Postgres and re-caches —
a TTL'd payload never drops a suggestion. A job evicted from the DB is skipped.

**Explicit refresh — `POST /suggestions/refresh`:** when the client has traversed every
page (`has_next` false) it asks for fresh listings. The endpoint enqueues
`refill_suggestion_pool` (dedup'd via arq `_job_id`), which re-runs the user's queries
against JSearch (20 pages each) and rebuilds the pool. The old pool keeps serving until the
rebuild overwrites it — no gap. Refreshing is always the client's explicit call; nothing
rebuilds the pool behind its back.

**Invalidation (not incremental patching):** the pool is dropped (`DEL pool/meta`) whenever
the query set changes — on `regenerate_queries_for_user`, and on a genuinely new/promoted
user search. The next `GET` rebuilds it synchronously. A plain repeat search does nothing.

**Single job — `GET /jobs/{job_id}`:** returns the job with the current user's fit
attached. Cache-first: if the pool's `meta:{uid}` + `job:{id}` are alive, serve those (zero
embedding cost — safe because invalidation keeps the cache consistent with the CV/query
set); on a miss, compute fresh (one CV embed + one pgvector lookup scoped to that job's
vector + keyword match). No CV yet → the job comes back with `fit=null` and an
"upload a CV" reason. Viewing a job never consumes pool state.

### 6. Daily eviction — cron, 03:00 UTC

```
jobs with updated_at < now() - 7 days
  AND not on anyone's kanban board          (saved/applied jobs are pinned)
  -> read the queries that traced to them   (BEFORE deleting — the cascade wipes traces)
  -> DELETE the jobs                        (query_job_trace rows cascade away)
  -> delete their vectors from the `jobs` collection
  -> re-enqueue fetch_jobs_for_query for each affected query
```

Re-fetching re-upserts any listing still live at the provider (refreshing `updated_at`);
genuinely dead postings stay gone. The join has **no `source` filter**, so user-typed
queries are re-collected exactly like AI ones. A job with no trace at all (nothing wants it)
is evicted with no re-fetch.

### 7. Agent chatbot — `POST /agent/chat` (authenticated)

A conversational career assistant (`app/agent/`) over a tool-calling
`ChatGroq.bind_tools(...)` loop (`get_agent_chat()`, temperature 0.4). Each turn:

```
build_system_prompt()        -> CV summary (always) + selected job (if job_id) + anti-hallucination rules
assemble_history_for_llm()   -> last few messages verbatim + top-k older messages by relevance
loop (<= 5 iters): model.ainvoke -> run any tool_calls -> feed results back
persist the user + assistant messages (with tool_calls / artifact)
```

**Threading is automatic — the client never manages ids.** An omitted/blank/unknown
`conversation_id` **continues the user's most recent conversation**; a thread is created
(system `str(uuid4())`) only when there is nothing to continue or the request sets
`new_conversation: true`. A `conversation_id` belonging to another user falls through to
the same auto behavior rather than leaking a 404 signal, and an unknown `job_id` is ignored
(no FK error) — **the chat endpoint never 404s on ids**. The response always returns the
resolved `conversation_id`, so clients that want explicit threading can echo it back.

**Grounding & memory.** The system prompt injects the CV and, when the client sends a
`job_id`, that job — the model is told to use only those facts and to call a tool rather than
guess. History is **not replayed wholesale**: it's RAG over a `chat_messages` pgvector
collection (recent turns verbatim + the older messages most relevant to the new question).

**Tools** (`app/agent/services/tools.py`; we run them ourselves so each gets the authed
`session`/`user_id`/`arq`/`conversation_id` via `ToolContext`):

| Tool | Does |
|---|---|
| `search_live_jobs` | JSearch → upsert + embed → job cards, with the full flow-#3 bookkeeping (`save_searched_query`, `write_traces`, pool invalidation, regeneration check) — a search through the agent counts exactly like a manual one. |
| `search_saved_jobs` | Semantic recall over the `jobs` collection (no live call). |
| `get_job_details` | A stored job's full details + the user's fit score. |
| `get_fit_score` | The user's fit number + reason + matched terms for a job (lighter than `get_job_details`). |
| `analyze_gap` | CV-vs-job matched/missing skills — **inline** `GapAnalysis` artifact (not persisted). |
| `generate_roadmap` | Structured roadmap (excludes CV skills), grouped into timed phases, with a grounded `description`. **Persisted** to `agent_roadmaps` and updated in place per conversation. Auto-saves the job to the board. |
| `draft_cover_letter` | Cover letter claiming only CV-supported experience. **Persisted** to `agent_cover_letters`, one per conversation. Auto-saves the job to the board. |

Roadmap and cover-letter tools return the persisted **read** shape (carrying ids, goal
`status`, `description`, and the referenced job's card) as the turn's `artifact`; the LLM
sees a `*Draft` schema via `with_structured_output` (no ids/status) and refinement
reconciles goals by title, **preserving user-set status**.

**Direct generation (no chat).** `POST /agent/roadmaps/generate` `{job_id?, target_role?,
adjustments?}` — at least one of job/role; role-only builds a *general* roadmap, and a
job-grounded one records that job. `POST /agent/cover-letters/generate` `{job_id,
adjustments?}`. Both update in place per job (`conversation_id IS NULL` scope) and
auto-save the job to the board.

**Other endpoints.** `GET /agent/conversations`, `GET /agent/conversations/{id}` (history);
`GET /agent/roadmaps`, `GET /agent/roadmaps/{id}` (goals grouped by phase, job card
attached), `GET /agent/roadmaps/{id}/goals`, `PATCH /agent/goals/{goal_id}` (status),
`DELETE /agent/roadmaps/{id}` (goals cascade), `DELETE /agent/goals/{goal_id}`;
`GET /agent/cover-letters`, `GET /agent/cover-letters/{id}`,
`PATCH /agent/cover-letters/{id}`, `DELETE /agent/cover-letters/{id}`. All
ownership-checked.

### 8. Kanban board — `/board`

A per-user pipeline of jobs: columns **`saved` → `applied` → `accepted` / `rejected`**
(`saved_jobs` table, one row per `(user, job)`).

**How jobs get on it.** Commitment, not inspection: selecting a job as a chat thread's
focus, generating a roadmap or cover letter for it (chat tool or direct endpoint), or a
manual `POST /board/jobs {job_id, status?}`. Viewing details, fit scores, gap analyses,
and search results never auto-save. `ensure_saved` is a no-op when the job is already on
the board — it never moves a card the user placed.

**Endpoints.** `GET /board` (grouped by column, each item carrying the `JobCard`);
`POST /board/jobs`; `PATCH /board/jobs/{job_id}` (move column);
`DELETE /board/jobs/{job_id}?delete_artifacts=` — the response lists the roadmaps and
cover letters generated for that job so the frontend can ask the user; `true` cascades the
deletion in one call. Job ids resolve as internal id **or** provider `external_id`
(`resolve_job_id`).

**Eviction pin.** Jobs on anyone's board are excluded from the daily eviction — a listing
the user applied to must survive even after the provider stops returning it.

---

## Background tasks

Defined in `app/task_manager/tasks.py`, registered in `app/task_manager/settings.py`.

| Task | Trigger | Does |
|---|---|---|
| `fetch_jobs_for_query(query_id, query_text)` | enqueued per query | JSearch (20 pages) → upsert + batch-embed jobs → `write_traces()` |
| `regenerate_queries_for_user(user_id)` | CV upload, login safety net, >50% user-search ratio | CV + past searches → Groq → replace query set → enqueue a fetch per query → invalidate suggestion pool |
| `build_suggestion_pool(user_id)` | login warm-build (cold `GET` builds synchronously in-request) | semantic-search + fit-score → write `pool`/`meta`/`job:` to Redis |
| `refill_suggestion_pool(user_id)` | `POST /suggestions/refresh`, or a cold `GET` finding an empty DB | recollect the user's queries (20 pages each) → rebuild the pool |
| `evict_stale_jobs()` | cron, daily 03:00 | 7-day eviction (above) |

Conventions worth preserving:

- **Blocking work goes through `asyncio.to_thread`.** `requests`, the Jina embedding
  client, and `PGVector.delete()` are all synchronous; calling them inline in an `async`
  task would stall the worker's event loop.
- **Tasks open their own `Session`.** `get_session` is a FastAPI generator dependency and
  cannot be used outside a request.
- **Tasks enqueue follow-up work via `ctx["redis"]`**, not a second pool.
- **`max_jobs = 5`** caps concurrent JSearch calls so a burst of queries doesn't trip the
  provider's rate limit.
- **Cron coroutines must not also be listed in `functions`.**

---

## Feature status

**Done**
- [x] Register / login (JWT), `GET /auth/me`
- [x] CV upload → parse (Groq) → structured storage + section embeddings; CV semantic search (`POST /cv/search`)
- [x] Job fetch from JSearch — API-key rotation, 20-page depth, batched embedding — upserted on `external_id`
- [x] System-driven query generation (CV upload, login safety net, search-ratio trigger), with `query_job_trace` provenance and `(user_id, query)` dedup + AI→user promotion
- [x] Suggestions: fit scorer (0.5 keyword + 0.5 semantic, no LLM, human-readable reason), paginated Redis pool with synchronous cold build, explicit `POST /suggestions/refresh`, cache-first `GET /jobs/{job_id}`
- [x] Agent chatbot: tool-calling loop, CV/job-grounded prompt, RAG chat memory, automatic threading
- [x] Agent tools: live/saved job search, job details, fit score, gap analysis, roadmap, cover letter
- [x] Persisted roadmaps (phased goals, statuses, description, job reference) and cover letters — generated in chat or directly, refined in place, full read/patch/delete
- [x] Kanban board (`saved`/`applied`/`accepted`/`rejected`): auto-save on commitment, manual saves, association prompt on removal, eviction pinning
- [x] arq worker: fetch, regenerate, pool build/refill, daily 7-day eviction with re-fetch

**Not started**
- [ ] Pagination on `GET /queries`
- [ ] Case-insensitive query dedup (`"Python Developer"` vs `"python developer"` are distinct)
- [ ] Alembic migrations (schema currently comes from `SQLModel.metadata.create_all`, which
      **never alters existing tables** — column changes require a manual drop)
- [ ] Tests

---

## Gotchas

- `create_db_and_tables()` only creates **missing** tables. Changing a column type or
  adding a column to an existing table does nothing until you drop it. There is no
  migration tool yet.
- A model must be **imported** before `create_all` runs or its table is silently skipped.
  The `include_router(...)` calls in `main.py` are what pull the models in. **The worker
  has its own import surface** — it never imports `main`, so any model its tasks touch
  (even only as an FK target, like `User`) must be imported in `task_manager/tasks.py`, or
  FK resolution fails at runtime with `NoReferencedTableError`.
- `Job.id`, `Query.id`, and `User.id` are all UUID **strings** (`VARCHAR`), not Postgres
  `UUID`. Keep FK columns as `str` to match.
- **JSearch caps `num_pages` at 20** (~10 listings/page); `JobSearchQuery` defaults to that
  max so every fetch path pulls as deep as the provider allows.
- **Job embedding is batched** (`index_job_documents`, chunks of 50) and documents must be
  built **before** `session.commit()` — commit expires the ORM objects, and touching them
  afterwards costs one lazy-refresh SELECT per job.
- `arq` needs the Redis wire protocol. The `upstash_redis` package is a REST client and
  cannot drive it — everything speaks TCP through Upstash's `rediss://` endpoint. (REST
  creds may sit in `.env` for a future serverless deploy; they are deliberately unused.)
- **Upstash resets long-lived TCP connections** (idle culling / LB rotation) and arq's
  defaults assume a local Redis (1s connect timeout, no command retry). Both processes must
  build their pool from `arq_redis_settings()` in `app/task_manager/settings.py` — the
  single source of truth. Two sharp edges inside it:
  - redis-py retries a command **only if the error's class is listed in `retry_on_error`**
    (`Redis._disconnect_raise`); a `Retry` policy alone is never consulted for unlisted
    classes. "Connection reset by peer" needs `ConnectionError` whitelisted.
  - never set `retry_on_timeout=True` — redis-py appends `TimeoutError` to the *shared*
    `retry_on_error` list on every connection built.
- The retry policy rides out blips (~15s); a **sustained Redis outage still exits the
  worker** and nothing restarts it locally. On deployment, add a process restart policy —
  e.g. Railway's `restartPolicyType: ON_FAILURE` with a Procfile `worker:` entry (the
  setup praxis, this app's sibling project, runs).
