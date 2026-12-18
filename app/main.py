"""Warewulf tutorial server: serves the built Zensical site and a small progress API.

Progress is stored per learner in SQLite (WW_DATA_DIR/progress.db).
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

SITE_DIR = Path(os.environ.get("WW_SITE_DIR", Path(__file__).resolve().parent.parent / "site"))
DATA_DIR = Path(os.environ.get("WW_DATA_DIR", "/data"))
MANIFEST_PATH = Path(os.environ.get("WW_MANIFEST", SITE_DIR / "manifest.json"))
AUTH = os.environ.get("WW_TUTORIAL_AUTH", "").strip()  # "user:pass" enables HTTP basic auth

LEARNER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")
BACKUP_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS learners (
  name TEXT PRIMARY KEY,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
  learner TEXT NOT NULL REFERENCES learners(name) ON DELETE CASCADE,
  step_id TEXT NOT NULL,
  done_at TEXT NOT NULL,
  PRIMARY KEY (learner, step_id)
);
CREATE TABLE IF NOT EXISTS sessions (
  learner TEXT NOT NULL REFERENCES learners(name) ON DELETE CASCADE,
  session_id TEXT NOT NULL,
  completed_at TEXT NOT NULL,
  PRIMARY KEY (learner, session_id)
);
CREATE TABLE IF NOT EXISTS notes (
  learner TEXT NOT NULL REFERENCES learners(name) ON DELETE CASCADE,
  session_id TEXT NOT NULL,
  body TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (learner, session_id)
);
CREATE TABLE IF NOT EXISTS breakfix (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  learner TEXT NOT NULL REFERENCES learners(name) ON DELETE CASCADE,
  case_no INTEGER NOT NULL,
  minutes REAL NOT NULL,
  stage TEXT NOT NULL DEFAULT '',
  root_cause TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- manifest

def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {"version": 1, "modules": [], "totals": {"sessions": 0, "steps": 0}}
    return json.loads(MANIFEST_PATH.read_text())


MANIFEST = load_manifest()
SESSION_IDS = {s["id"] for m in MANIFEST["modules"] for s in m["sessions"]}
STEP_IDS = {st["id"] for m in MANIFEST["modules"] for s in m["sessions"] for st in s["steps"]}


# ---------------------------------------------------------------- database

def db_path() -> Path:
    return DATA_DIR / "progress.db"


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.execute("PRAGMA journal_mode = WAL")
        c.executescript(SCHEMA)


def check_learner(name: str) -> str:
    if not LEARNER_RE.match(name):
        raise HTTPException(422, "Learner name: 1–32 chars, letters/digits/._- , starting with a letter or digit")
    return name


def ensure_learner(c: sqlite3.Connection, name: str) -> None:
    c.execute("INSERT OR IGNORE INTO learners(name, created_at) VALUES (?, ?)", (check_learner(name), now()))


# ---------------------------------------------------------------- app

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Warewulf tutorial", docs_url="/api/docs", redoc_url=None,
              openapi_url="/api/openapi.json", lifespan=lifespan)


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    if AUTH and request.url.path != "/healthz":
        header = request.headers.get("authorization", "")
        ok = False
        if header.startswith("Basic "):
            try:
                supplied = base64.b64decode(header[6:]).decode()
                ok = secrets.compare_digest(supplied, AUTH)
            except Exception:
                ok = False
        if not ok:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="ww-tutorial"'})
    return await call_next(request)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict:
    with db() as c:
        c.execute("SELECT 1")
    return {"status": "ok", "sessions": len(SESSION_IDS), "steps": len(STEP_IDS)}


@app.get("/api/manifest")
def manifest() -> dict:
    return MANIFEST


# ---- learners

class LearnerIn(BaseModel):
    name: str


@app.get("/api/learners")
def learners() -> list[dict]:
    with db() as c:
        rows = c.execute(
            """
            SELECT l.name,
                   (SELECT COUNT(*) FROM steps s WHERE s.learner = l.name) AS steps_done,
                   (SELECT COUNT(*) FROM sessions s WHERE s.learner = l.name) AS sessions_done,
                   (SELECT MAX(t) FROM (
                      SELECT done_at AS t FROM steps WHERE learner = l.name
                      UNION ALL SELECT completed_at FROM sessions WHERE learner = l.name
                      UNION ALL SELECT updated_at FROM notes WHERE learner = l.name
                      UNION ALL SELECT created_at FROM breakfix WHERE learner = l.name)) AS last_activity
            FROM learners l ORDER BY l.name COLLATE NOCASE
            """
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/learners", status_code=201)
def add_learner(body: LearnerIn) -> dict:
    with db() as c:
        ensure_learner(c, body.name)
    return {"name": body.name}


@app.delete("/api/learners/{learner}", status_code=204)
def delete_learner(learner: str) -> Response:
    check_learner(learner)
    with db() as c:
        c.execute("DELETE FROM learners WHERE name = ?", (learner,))
    return Response(status_code=204)


# ---- progress

class DoneIn(BaseModel):
    done: bool


@app.get("/api/progress/{learner}")
def progress(learner: str) -> dict:
    check_learner(learner)
    with db() as c:
        steps = {r["step_id"]: r["done_at"] for r in c.execute(
            "SELECT step_id, done_at FROM steps WHERE learner = ?", (learner,))}
        sessions = {r["session_id"]: r["completed_at"] for r in c.execute(
            "SELECT session_id, completed_at FROM sessions WHERE learner = ?", (learner,))}
        notes = [r["session_id"] for r in c.execute(
            "SELECT session_id FROM notes WHERE learner = ? AND body != ''", (learner,))]
    return {"learner": learner, "steps": steps, "sessions": sessions, "notes": notes}


@app.put("/api/progress/{learner}/steps/{step_id}")
def set_step(learner: str, step_id: str, body: DoneIn) -> dict:
    if step_id not in STEP_IDS:
        raise HTTPException(404, f"Unknown step {step_id}")
    with db() as c:
        ensure_learner(c, learner)
        if body.done:
            c.execute("INSERT OR IGNORE INTO steps VALUES (?, ?, ?)", (learner, step_id, now()))
        else:
            c.execute("DELETE FROM steps WHERE learner = ? AND step_id = ?", (learner, step_id))
    return {"step": step_id, "done": body.done}


@app.put("/api/progress/{learner}/sessions/{session_id}")
def set_session(learner: str, session_id: str, body: DoneIn) -> dict:
    if session_id not in SESSION_IDS:
        raise HTTPException(404, f"Unknown session {session_id}")
    with db() as c:
        ensure_learner(c, learner)
        if body.done:
            c.execute("INSERT OR IGNORE INTO sessions VALUES (?, ?, ?)", (learner, session_id, now()))
        else:
            c.execute("DELETE FROM sessions WHERE learner = ? AND session_id = ?", (learner, session_id))
    return {"session": session_id, "done": body.done}


# ---- notes

class NoteIn(BaseModel):
    body: str = Field(max_length=100_000)


@app.get("/api/notes/{learner}/{session_id}")
def get_note(learner: str, session_id: str) -> dict:
    check_learner(learner)
    if session_id not in SESSION_IDS:
        raise HTTPException(404, f"Unknown session {session_id}")
    with db() as c:
        row = c.execute("SELECT body, updated_at FROM notes WHERE learner = ? AND session_id = ?",
                        (learner, session_id)).fetchone()
    return {"body": row["body"] if row else "", "updated_at": row["updated_at"] if row else None}


@app.put("/api/notes/{learner}/{session_id}")
def put_note(learner: str, session_id: str, body: NoteIn) -> dict:
    if session_id not in SESSION_IDS:
        raise HTTPException(404, f"Unknown session {session_id}")
    ts = now()
    with db() as c:
        ensure_learner(c, learner)
        c.execute(
            "INSERT INTO notes VALUES (?, ?, ?, ?) "
            "ON CONFLICT(learner, session_id) DO UPDATE SET body = excluded.body, updated_at = excluded.updated_at",
            (learner, session_id, body.body, ts))
    return {"updated_at": ts}


# ---- break/fix scoreboard

class BreakfixIn(BaseModel):
    learner: str
    case_no: int = Field(ge=1, le=99)
    minutes: float = Field(gt=0, le=600)
    stage: str = Field(default="", max_length=100)
    root_cause: str = Field(default="", max_length=2000)


@app.get("/api/breakfix")
def list_breakfix(learner: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM breakfix", ()
    if learner:
        check_learner(learner)
        q, args = q + " WHERE learner = ?", (learner,)
    with db() as c:
        return [dict(r) for r in c.execute(q + " ORDER BY created_at DESC, id DESC", args)]


@app.post("/api/breakfix", status_code=201)
def add_breakfix(body: BreakfixIn) -> dict:
    with db() as c:
        ensure_learner(c, body.learner)
        cur = c.execute(
            "INSERT INTO breakfix(learner, case_no, minutes, stage, root_cause, created_at) VALUES (?,?,?,?,?,?)",
            (body.learner, body.case_no, body.minutes, body.stage.strip(), body.root_cause.strip(), now()))
        return {"id": cur.lastrowid}


@app.delete("/api/breakfix/{entry_id}", status_code=204)
def delete_breakfix(entry_id: int) -> Response:
    with db() as c:
        c.execute("DELETE FROM breakfix WHERE id = ?", (entry_id,))
    return Response(status_code=204)


# ---- export / backup / restore

@app.get("/api/export/{learner}.md", response_class=PlainTextResponse)
def export_md(learner: str) -> PlainTextResponse:
    p = progress(learner)
    with db() as c:
        notes = {r["session_id"]: r["body"] for r in c.execute(
            "SELECT session_id, body FROM notes WHERE learner = ?", (learner,))}
    bf = list_breakfix(learner)
    total_steps = MANIFEST["totals"]["steps"] or 1
    lines = [
        f"# Warewulf tutorial: {learner}",
        "",
        f"Exported {now()}. Sessions complete: **{len(p['sessions'])}/{len(SESSION_IDS)}**, "
        f"steps done: **{len(p['steps'])}/{len(STEP_IDS)}** ({100 * len(p['steps']) // total_steps}%).",
        "",
    ]
    for m in MANIFEST["modules"]:
        lines += [f"## {m['title']}", ""]
        for s in m["sessions"]:
            mark = "x" if s["id"] in p["sessions"] else " "
            when = f" (completed {p['sessions'][s['id']][:10]})" if s["id"] in p["sessions"] else ""
            lines.append(f"### [{mark}] {s['title']}{when}")
            lines.append("")
            for st in s["steps"]:
                lines.append(f"- [{'x' if st['id'] in p['steps'] else ' '}] {st['title']}")
            body = notes.get(s["id"], "").strip()
            if body:
                lines += ["", "**Notes**", "", body]
            lines.append("")
    if bf:
        lines += ["## Break/fix scoreboard", "", "| When | Case | Minutes | Stage | Root cause |", "|---|---|---|---|---|"]
        for r in bf:
            rc = r["root_cause"].replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {r['created_at'][:10]} | {r['case_no']} | {r['minutes']:g} | {r['stage']} | {rc} |")
        lines.append("")
    return PlainTextResponse(
        "\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ww-tutorial-{learner}.md"'},
    )


TABLES = {
    "learners": ("name", "created_at"),
    "steps": ("learner", "step_id", "done_at"),
    "sessions": ("learner", "session_id", "completed_at"),
    "notes": ("learner", "session_id", "body", "updated_at"),
    "breakfix": ("id", "learner", "case_no", "minutes", "stage", "root_cause", "created_at"),
}


@app.get("/api/backup")
def backup() -> JSONResponse:
    data: dict = {"version": BACKUP_VERSION, "exported_at": now()}
    with db() as c:
        for t, cols in TABLES.items():
            data[t] = [dict(r) for r in c.execute(f"SELECT {', '.join(cols)} FROM {t}")]
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="ww-tutorial-backup-{stamp}.json"'})


@app.post("/api/restore")
async def restore(request: Request) -> dict:
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(400, "Body must be a JSON backup")
    if not isinstance(data, dict) or data.get("version") != BACKUP_VERSION:
        raise HTTPException(400, f"Unsupported backup (expected version {BACKUP_VERSION})")
    counts = {}
    with db() as c:
        for t in reversed(list(TABLES)):
            c.execute(f"DELETE FROM {t}")
        for t, cols in TABLES.items():
            rows = data.get(t, [])
            if not isinstance(rows, list):
                raise HTTPException(400, f"'{t}' must be a list")
            for r in rows:
                if t == "learners":
                    check_learner(str(r.get("name", "")))
                c.execute(
                    f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                    [r.get(col) for col in cols])
            counts[t] = len(rows)
    return {"restored": counts}


# ---- static site (must be mounted last so /api routes win)

if SITE_DIR.exists():
    app.mount("/", StaticFiles(directory=SITE_DIR, html=True), name="site")
