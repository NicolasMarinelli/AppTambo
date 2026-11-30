# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

AppCami is a monorepo of independent microservices (docs and UI strings are in Spanish). Each has its own backend, frontend, dependencies and `.env`:

| Dir | Backend | Frontend | Host ports (backend / frontend) |
|---|---|---|---|
| `task-verifier/` | FastAPI + SQLAlchemy + Alembic | React + Vite (JS) | 8000 / 5173 |
| `tambo/` | FastAPI + SQLAlchemy + Alembic | React + Vite + TypeScript | 8001 / 5174 |
| `laboratorio/` | FastAPI + SQLAlchemy + Alembic | React + Vite + TypeScript | 8002 / 5175 |
| `landing/` | — | static `index.html` served by nginx (links to the 3 apps; no session/state) | 3000 |

Inside containers every service listens on 8000/5173; only the host mapping differs (see root `docker-compose.yml`). The root `README.md` has the full rationale.

## Commands

```bash
# Setup (once): root .env for shared Postgres + each backend's .env
cp .env.example .env
cp task-verifier/backend/.env.examples task-verifier/backend/.env   # note the "s"
cp tambo/backend/.env.example tambo/backend/.env
cp laboratorio/backend/.env.example laboratorio/backend/.env        # JWT_SECRET_KEY must equal tambo's

docker compose up -d --build            # everything (dev: source dirs are bind-mounted)
cd tambo && docker compose -f docker-compose.standalone.yml up -d --build   # one service, own Postgres on 5432
```

Don't run a standalone compose at the same time as the root one (Postgres port clash). `laboratorio` has no standalone compose.

Backend tests (pytest, from a service's `backend/`): `pytest`, single test `pytest tests/test_auth.py::test_name`. Migrations: `alembic upgrade head` / `alembic revision --autogenerate -m "..."` (run in the backend container; prod images run `alembic upgrade head` on start).

Frontend (from `<service>/frontend`): `npm run dev`, `npm run build` (tambo/laboratorio run `tsc -b` first), `npm run lint` (tambo's script exists; verify eslint config before relying on it).

## Architecture

- **One shared Postgres instance, separate roles/DBs.** `infra/postgres-init/init-multiple-dbs.sh` creates a role+DB per service only the first time the volume is created; for an existing volume the SQL must be applied by hand (see `laboratorio/README.md`).
- **task-verifier is fully isolated** (own roles supervisor/operario/empresa, own users, own DB) — deliberate.
- **tambo + laboratorio share auth.** laboratorio has no users table: it reads `users` from tambo's DB (`cami`) with a separate read-only Postgres role, and owns its own `laboratorio` schema there. Same password hash and same JWT secret/scheme, so a token from one works in the other; only roles `admin`/`laboratorio` may enter laboratorio. Consequences:
  - laboratorio's `alembic/env.py` is restricted to the `laboratorio` schema — never let it generate DDL for `public.users`.
  - Changes to tambo's `User` model/JWT/hash must stay compatible with `laboratorio/backend/app/models/user.py` and `core/security.py`.
  - laboratorio tests use in-memory SQLite with `schema_translate_map` flattening the schemas and `StaticPool` (see `tests/conftest.py`); Postgres-specific behavior isn't covered.
- **laboratorio's flow**: sample photo + reference photos (Cloudinary via `services/storage.py`) → Claude vision (`services/ia_service.py`) → human lab validation before the result is final.
- **tambo**: calf births. Caravana/SENASA numbers come from `SequenceCounter` rows via `services/sequences.py` (`SELECT ... FOR UPDATE` inside the caller's transaction — don't bypass it). Edits are traced in `calf_record_audit`.
  - Every calf, alive or dead, gets a caravana ("número de cría", one sequence per sex, unique within a sex — enforced by partial unique indexes, migration 0002) and a SENASA number (single shared sequence, unique). A calf that dies keeps both; only changing its *sex* moves it to the other caravana sequence (409 + `confirm_numbering_change`). The suggested next number is always max-used + 1 (manual edits raise the watermark via `set_sequence_watermark`).
  - Extra modules, each a table with `calf_record_id` UNIQUE (one row per calf, kept as history if the calf later dies): `serum_analyses` (only alive + `calostro_tipo=natural`), `calf_deaths` (flips `tipo_cria` vivo→muerto same sex, free-text cause, doesn't touch numbering), `nursery_releases` (alive only, weight). Each exposes `/eligible-calves` for its dropdown; the backend re-validates on POST.
  - `calostro_tipo` value `preparado` is shown as "Fórmula" in the UI only — don't rename the enum value.
  - tambo API tests use `TestClient` + SQLite `StaticPool` (`tests/conftest.py`: `client` fixture). Run them in the container (`docker exec appcami_tambo_backend python -m pytest -q`); host Python is 3.9 and the code needs 3.10+. Local DB dumps go in `tambo/backups/` (gitignored); `cami` can't dump the `laboratorio` schema, use `pg_dump -n public`.
- **Deployment (Railway)**: each service has `Dockerfile` (dev, reload) and `Dockerfile.prod` (uses `$PORT`, runs migrations first for tambo/laboratorio; frontends/landing via nginx).
