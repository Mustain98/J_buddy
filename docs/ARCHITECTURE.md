# J_buddy — Architecture

A job-matching backend. A user uploads a CV; the system parses it, derives job-search
queries from it, fetches matching listings from a job board, and keeps both the CV and the
jobs as embeddings so they can be matched semantically.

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

### Vector collections

Both live in `langchain_pg_embedding`, partitioned by `collection_name`:

| Collection | Contents | Document id |
|---|---|---|
| `cv_sections` | One chunk per skill-group / experience / project / education / certification | the section row's `id` |
| `jobs` | One chunk per job (title + company + location + description + qualifications + responsibilities) | the job's `id` |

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
`regenerate_queries_for_user`. This catches CVs uploaded before automatic generation
existed. The `total == 0` guard makes it self-limiting — once queries exist, later logins
enqueue nothing.

### 3. Job search — `POST /jobs/get_live_jobs` (authenticated)

```
getjobs()                     -> JSearch -> upsert each Job -> index_job() (embed)
save_searched_query()         -> upsert a cv_queries row, source="user", priority=5
write_traces()                -> link those jobs to that query
should_regenerate()?          -> enqueue regenerate_queries_for_user
```

`getjobs` is fully synchronous (blocking `requests` + blocking embedding calls), so the
endpoint runs it via `asyncio.to_thread` to keep the event loop free.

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

### 5. Suggestions — `GET /suggestions?limit=N`

A per-user ranked feed backed entirely by **Redis** (the arq pool doubles as the client).

**Fit score** (`app/suggestions/fitscorer.py`, pure, no LLM):
`fit = round(100 * (0.5 * keyword + 0.5 * semantic))`, 0–100.
- *keyword*: fraction of the CV's skills + past role titles found in the job text
  (case-insensitive, word-boundary). The matched terms drive the `reason` string.
- *semantic*: cosine relevance of the job to the CV, from one
  `similarity_search_with_relevance_scores` over the whole `jobs` collection.

**Redis layout** (all keys TTL **3 days**):

| Key | Type | Contents |
|---|---|---|
| `pool:{uid}` | ZSET | `job_id` → fit |
| `meta:{uid}` | HASH | `job_id` → `{fit, reason, matched}` |
| `served:{uid}` | SET | already handed out; excluded on rebuild |
| `job:{id}` | STRING | JSON payload, **shared across all users** (memory win) |

**Sliding window:** `GET` returns the top-N by fit, `ZREM`s them and `SADD`s to `served`, so
they never repeat. When `remaining < 10` it enqueues `refill_suggestion_pool`
(recollect the user's queries → rebuild). A missing pool returns `{status:"building"}` and
enqueues a build.

**Catalog exhaustion:** once a user has been served every job, a rebuild would be empty —
re-fetching the same listings can't help (same `external_id` → same job id → still served).
`build_suggestion_pool` detects this (0 rows + non-empty served set), clears `served`, and
rebuilds — the rotation restarts with best-fit jobs instead of an empty feed.

**Invalidation (not incremental patching):** the pool is dropped (`DEL pool/meta/served`)
and rebuilt lazily whenever the query set changes — on `regenerate_queries_for_user`, and on
a genuinely new/promoted user search. A plain repeat search does nothing.

**Single job — `GET /jobs/{job_id}`:** returns the job with the current user's fit
attached. Cache-first: if the pool's `meta:{uid}` + `job:{id}` are alive, serve those (zero
embedding cost — safe because invalidation keeps the cache consistent with the CV/query
set); on a miss, compute fresh (one CV embed + one pgvector lookup scoped to that job's
vector + keyword match). No CV yet → the job comes back with `fit=null` and an
"upload a CV" reason. Viewing a job never consumes pool state.

### 6. Daily eviction — cron, 03:00 UTC

```
jobs with updated_at < now() - 7 days
  -> read the queries that traced to them   (BEFORE deleting — the cascade wipes traces)
  -> DELETE the jobs                        (query_job_trace rows cascade away)
  -> delete their vectors from the `jobs` collection
  -> re-enqueue fetch_jobs_for_query for each affected query
```

Re-fetching re-upserts any listing still live at the provider (refreshing `updated_at`);
genuinely dead postings stay gone. The join has **no `source` filter**, so user-typed
queries are re-collected exactly like AI ones. A job with no trace at all (nothing wants it)
is evicted with no re-fetch.

---

## Background tasks

Defined in `app/task_manager/tasks.py`, registered in `app/task_manager/settings.py`.

| Task | Trigger | Does |
|---|---|---|
| `fetch_jobs_for_query(query_id, query_text)` | enqueued per query | JSearch → upsert + embed jobs → `write_traces()` |
| `regenerate_queries_for_user(user_id)` | CV upload, login safety net, >50% user-search ratio | CV + past searches → Groq → replace query set → enqueue a fetch per query → invalidate suggestion pool |
| `build_suggestion_pool(user_id)` | login warm-build, cold `GET /suggestions` | semantic-search + fit-score → write `pool`/`meta`/`job:` to Redis |
| `refill_suggestion_pool(user_id)` | `GET /suggestions` under threshold | recollect the user's queries → rebuild the pool |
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
- [x] CV upload → parse (Groq) → structured storage → section embeddings
- [x] CV semantic search (`POST /cv/search`)
- [x] Job fetch from JSearch with API-key rotation and graceful degradation
- [x] Job upsert on `external_id` + per-job embedding
- [x] LLM query generation from CV, with user searches folded in as an intent signal
- [x] `query_job_trace` provenance, written by both the worker and the manual-search route
- [x] Searched-query dedup on `(user_id, query)` with AI→user promotion
- [x] arq worker: fetch, regenerate, evict
- [x] System-driven generation (CV upload + login safety net + search-ratio trigger)
- [x] 7-day job eviction with re-fetch of affected queries
- [x] Fit scorer (0.5 keyword + 0.5 semantic, no LLM) with human-readable reason
- [x] Redis suggestion pool: ranked feed, shared payloads, sliding window + background refill
- [x] `GET /jobs/{job_id}` — single job with per-user fit score (cache-first)

**Not started**
- [ ] Pagination on `GET /queries` and job listings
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
- `arq` needs the Redis wire protocol. The `upstash_redis` package is a REST client and
  cannot drive it — use Upstash's TCP endpoint. (REST creds may sit in `.env` for a future
  serverless deploy; they are deliberately unused. Decision settled: TCP everywhere.)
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
  praxis uses Railway's `restartPolicyType: ON_FAILURE` with a Procfile `worker:` entry.
