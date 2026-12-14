# TaskFlow – tasks & habits

[![CI](https://github.com/nezikl481-lab/taskflow/actions/workflows/ci.yml/badge.svg)](https://github.com/nezikl481-lab/taskflow/actions/workflows/ci.yml)

**Live:** https://taskflow-z24l.onrender.com

_Free hosting on Render: after a pause the first request can take ~30 seconds while the server wakes up._

A Kanban task board and a **daily habit tracker** with user accounts, profile photos and GDPR tools.
**Backend:** Python, FastAPI, SQLModel, **PostgreSQL**, **Alembic** migrations · **Frontend:** HTML, CSS, vanilla JavaScript

Try it with the demo account: **demo@taskflow.dev / demo1234** (button "Try the demo account").

## Features

- **Sign up / log in / log out**
  - passwords hashed with **PBKDF2-SHA256** (600 000 rounds, random salt per user)
  - random login token (`secrets.token_urlsafe`); the database keeps only its **SHA-256 hash**
  - tokens expire after 7 days; logout deletes the token
  - the same error for "unknown e-mail" and "wrong password"
- **Tasks**: create, edit, delete; status, priority, deadline
- **Board** with three columns and **drag & drop** (HTML5 Drag and Drop API) with an optimistic update and rollback on error
- Search (with debounce), priority filter, sorting by date, deadline or priority
- **Overdue** tasks are highlighted
- **Statistics** calculated in SQL with `GROUP BY`: tasks per status, overdue, done in the last 7 days
- Each user sees **only their own tasks** (another user's task returns `404`)
- **Habits** 🔥
  - daily check-ins, **current and best streak**, success rate for 30 days
  - week strip to mark past days, **activity map** for 18 weeks (like GitHub's contribution graph)
  - streak logic in pure functions (`app/streaks.py`), a unique index stops double check-ins
  - "today" comes from the browser, so the user's own time zone decides the date
- **Profile photo**: upload, the server checks it's a real image (Pillow), crops it to 256 × 256 and **removes EXIF metadata** (e.g. GPS position)
- **Privacy (GDPR / RODO)**: export all my data as JSON, delete account (asks for the password), change password (logs out other devices), privacy policy page
- **Security**: login blocked for 15 minutes after 5 wrong passwords (`429`), security headers, the shared demo account can't change its password or photo
- **Dark / light theme** (remembered in the browser, follows the system setting)
- 21 automated tests (pytest), run on **SQLite and PostgreSQL** in CI

## API

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | – | create account, returns token |
| POST | `/api/auth/login` | – | returns token |
| GET | `/api/auth/me` | ✔ | current user |
| POST | `/api/auth/logout` | ✔ | delete token |
| GET | `/api/tasks?status=&priority=&q=&sort=created\|due\|priority` | ✔ | list |
| POST | `/api/tasks` | ✔ | create |
| GET / PATCH / DELETE | `/api/tasks/{id}` | ✔ | read / partial update / delete |
| GET | `/api/tasks/stats` | ✔ | dashboard numbers |
| GET / POST | `/api/habits` | ✔ | habits with streaks / create |
| PATCH / DELETE | `/api/habits/{id}` | ✔ | edit / delete |
| POST | `/api/habits/{id}/toggle?day=` | ✔ | check or uncheck a day |
| GET | `/api/habits/{id}/history?weeks=18` | ✔ | days for the activity map |
| POST / GET / DELETE | `/api/account/avatar` | ✔ | upload / get / remove the photo |
| GET | `/api/account/export` | ✔ | all my data as JSON |
| POST | `/api/account/password` | ✔ | change password |
| DELETE | `/api/account` | ✔ | delete account and all data |

Auth header: `Authorization: Bearer <token>`. Docs: `/docs`.

## Project structure

```
app/
  main.py          app, startup, serves the frontend
  database.py      engine, session, runs migrations on start
  models.py        User, AuthToken, Task (+ Status, Priority enums)
  schemas.py       request / response models
  security.py      password hashing, tokens, current_user dependency
  seed.py          demo account
  routers/auth.py
  routers/tasks.py
frontend/
  index.html  css/style.css
  js/api.js        fetch wrapper (token, errors)
  js/app.js        login screen, board, drag & drop, dialog
migrations/        Alembic: env.py + versions/ (one file per schema change)
alembic.ini
tests/             incl. test_migrations.py (models = migrations, downgrade/upgrade)
```

## Database and migrations

- Production uses **PostgreSQL** (a free Render database, `DATABASE_URL` comes from `render.yaml`).
  Locally, without `DATABASE_URL`, the app uses a SQLite file, so it starts with no setup.
- The schema is managed by **Alembic**. On every start the app runs `alembic upgrade head`:
  new migrations are applied, old ones are skipped.
- Change a model → create a migration → review it → commit:

```bash
alembic revision --autogenerate -m "add tags to tasks"
alembic upgrade head        # apply
alembic downgrade -1        # undo the last one
```

- `tests/test_migrations.py` fails if a model was changed without a migration, and checks that all migrations can be undone and applied again.
- `GET /api/health` shows which database the app is connected to.

Run against a local PostgreSQL:

```bash
set DATABASE_URL=postgresql://user:password@localhost:5432/taskflow
uvicorn app.main:app --reload
```

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000. Tests: `pytest`.

## Run with Docker

```bash
docker build -t taskflow .
docker run -p 8000:8000 taskflow
```

Open http://localhost:8000.

## Code quality

Every push runs **GitHub Actions** (`.github/workflows/ci.yml`):

1. `ruff check .` – linter (unused imports, common bugs, import order)
2. `ruff format --check .` – the code has one consistent style
3. `pytest` – all automated tests, twice: on SQLite and on a PostgreSQL 17 service container
4. `docker build` – the Docker image still builds

Run the same checks locally:

```bash
pip install ruff
ruff check . && ruff format --check . && pytest
```

## Possible next steps

- JWT or HttpOnly cookies instead of a token in `localStorage`
- moving tasks on touch screens (drag & drop API works only with a mouse)
- Redis for the login rate limit, so it works with several server instances

---

Author: **Oleksandr Andreichenko** · [GitHub](https://github.com/nezikl481-lab)
