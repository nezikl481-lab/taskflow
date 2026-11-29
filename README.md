# TaskFlow – task tracker

**Live:** https://taskflow-z24l.onrender.com

_Free hosting on Render: after a pause the first request can take ~30 seconds while the server wakes up._

A Kanban-style task tracker with user accounts.
**Backend:** Python, FastAPI, SQLModel, SQLite · **Frontend:** HTML, CSS, vanilla JavaScript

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
- 9 automated tests (pytest)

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

Auth header: `Authorization: Bearer <token>`. Docs: `/docs`.

## Project structure

```
app/
  main.py          app, startup, serves the frontend
  database.py      engine and session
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
tests/
```

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000. Tests: `pytest`.

## Possible next steps

- JWT or HttpOnly cookies instead of a token in `localStorage`
- moving tasks on touch screens (drag & drop API works only with a mouse)
- PostgreSQL and Alembic migrations

---

Author: **Oleksandr Andreichenko** · [GitHub](https://github.com/nezikl481-lab)
