# Warewulf 4.6 — Incoming Admin Tutorial

A self-hosted, hands-on course for the people taking over **Warewulf 4.6.2** administration on Sol: 24 sessions of 30–60 minutes each, a Mac-based VM lab, a physical x86_64 lab, break/fix drills and a day-2 runbook.

The site runs from **one Docker container** and tracks progress **per learner**: step checkboxes, session sign-off, autosaved notes, a team dashboard, and a break/fix scoreboard.

- Content: Markdown, built with [Zensical](https://zensical.org) (the successor to Material for MkDocs)
- Server: FastAPI + SQLite, serving the built site and a small JSON API
- Data: one SQLite file in a Docker volume (`ww-progress`)

---

## Quick start (Mac, Docker CLI)

You need a Docker engine: Docker Desktop, OrbStack, or Colima (`brew install colima docker docker-compose && colima start`).

```bash
git clone <this-repo-url> ww-tutorial
cd ww-tutorial
docker compose up -d --build
open http://localhost:8080
```

Then:

1. On **Start here**, click **Pick your name** (or use the 👤 badge, top right).
2. Open **Session 1** and work through it. Tick each step heading's checkbox, write in the **Notes** box, and click **Mark session complete** when the *Done when* criterion is met.
3. The **Dashboard** shows your progress, the team's, and export/backup buttons.

Stop / start / logs:

```bash
docker compose stop          # progress is kept
docker compose start
docker compose logs -f
docker compose ps            # STATUS should show (healthy)
```

Use a different port: `WW_PORT=9000 docker compose up -d`.

> **Colima note:** the image builds natively for arm64 on Apple Silicon. If `docker compose` isn't found, install the plugin (`brew install docker-compose`) and follow brew's note about `cliPluginsExtraDirs` in `~/.docker/config.json`.

---

## Sharing with the team

Progress is stored per learner name, so there are two ways to use it:

| Option | How | Notes |
|---|---|---|
| **Everyone runs their own** | Each person clones and runs `docker compose up -d --build` | Simplest. Nothing is exposed on the network. |
| **One shared instance** | Run it on a team host, publish the port on the LAN, **turn on auth** | One dashboard shows everyone's progress, and the scoreboard becomes a friendly competition. |

For a shared instance, create a `.env` file next to `compose.yaml`:

```bash
WW_TUTORIAL_AUTH=team:pick-a-long-password
```

Then change the port line in `compose.yaml` from `"127.0.0.1:${WW_PORT:-8080}:8080"` to `"${WW_PORT:-8080}:8080"` and run `docker compose up -d`. Everyone shares the one username/password. Learner names only separate progress; they aren't accounts. Put it behind your usual TLS reverse proxy if it leaves a trusted network.

> ⚠️ Don't run this on a Warewulf server's **cluster** interface, and don't put production secrets in your notes. The Session 23 fact sheet is about Sol's *setup*, not its credentials.

---

## Backup, restore, export

| What | How |
|---|---|
| My notes + progress as Markdown | Dashboard → **Export my notes & progress (.md)** · or `curl -O http://localhost:8080/api/export/<name>.md` |
| Full backup (all learners) | Dashboard → **Download backup** · or `curl -o backup.json http://localhost:8080/api/backup` |
| Restore (replaces everything) | Dashboard → **Restore from backup…** · or `curl -X POST -H 'Content-Type: application/json' --data-binary @backup.json http://localhost:8080/api/restore` |
| Raw database copy | `docker compose cp ww-tutorial:/data/progress.db ./progress.db` |
| Wipe all progress | `docker compose down -v` (**deletes the volume**) |

With auth on, add `-u team:password` to the `curl` commands.

Progress **survives rebuilds**. It lives in the `ww-progress` volume, not the image.

---

## Updating or editing content

All course content lives in `docs/` as Markdown.

```bash
# after editing docs/ or pulling changes:
docker compose up -d --build
```

Live preview while writing (content only, auto-reloads, no progress tracking):

```bash
docker compose -f compose.dev.yaml up --build     # http://localhost:8000
# or without Docker:
uv sync --all-groups && uv run zensical serve
```

### Content rules (enforced at build time)

Each session is one file: `docs/modules/<NN-module>/sNN.md`.

```markdown
---
title: "S04 · Image, node, first boot"
session: s04            # must match the file name
module: 02-install      # must match the folder
minutes: 45
lab: "Mac lab"
---

# Session 4 — Image, node, first boot

### 4.1 Import the base image {#s04-1}      ← every ### is a trackable step with an ID
...

!!! success "Done when"

    `sudo ssh n1 hostname` returns `n1`.

<div class="ww-session" data-session="s04"></div>   ← progress panel (exactly one)
```

- **Step IDs are permanent.** Progress is keyed to them, so you can reword a heading freely, but changing `{#s04-1}` orphans everyone's checkmark for that step. For new steps, use the next free number (`{#s04-5}`).
- Every `###` heading in a session page must have an ID.
- New session: add the file, add it to `nav` in `zensical.toml`, and add a link in the module's `index.md`.
- `scripts/build_manifest.py` checks all of this. The Docker build (and CI) fails on a violation, with a message naming the file.

---

## Development

```bash
uv sync --all-groups
uv run zensical build && uv run python scripts/build_manifest.py docs site/manifest.json
WW_DATA_DIR=./data uv run uvicorn app.main:app --reload --port 8080
uv run pytest -q
```

API docs (OpenAPI): <http://localhost:8080/api/docs>

| Endpoint | Purpose |
|---|---|
| `GET /healthz` | Container health check (never behind auth) |
| `GET /api/manifest` | Modules, sessions, step IDs (generated at build) |
| `GET/POST /api/learners`, `DELETE /api/learners/{name}` | Learners |
| `GET /api/progress/{name}` | All of one learner's step/session state |
| `PUT /api/progress/{name}/steps/{step_id}` | `{"done": true\|false}` |
| `PUT /api/progress/{name}/sessions/{sid}` | `{"done": true\|false}` |
| `GET/PUT /api/notes/{name}/{sid}` | Session notes |
| `GET/POST /api/breakfix`, `DELETE /api/breakfix/{id}` | Scoreboard |
| `GET /api/export/{name}.md` | Markdown export |
| `GET /api/backup`, `POST /api/restore` | Whole-database JSON backup/restore |

### Repo layout

```
├── compose.yaml / compose.dev.yaml / Dockerfile
├── zensical.toml            # site config + nav
├── docs/                    # course content (Markdown)
│   ├── modules/NN-*/        # module overview + one file per session
│   ├── reference/           # cheat sheet, questions for the current admin
│   └── assets/progress.js|css   # tracking UI
├── app/main.py              # FastAPI: API + static site
├── scripts/build_manifest.py    # content validator + manifest generator
├── scripts/split_modules.py     # one-time migration from the original 8 modules (reference only)
└── tests/test_api.py
```

### CI

`.github/workflows/ci.yml` validates content, builds the site, runs the API tests, and builds a multi-arch (`amd64` + `arm64`) image. On pushes to `main` and `v*` tags it publishes the image to `ghcr.io/<owner>/<repo>`, so teammates can skip building:

```bash
docker run -d --name ww-tutorial -p 127.0.0.1:8080:8080 -v ww-progress:/data ghcr.io/<owner>/<repo>:main
```

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Pages load but the banner says *Progress API unavailable* | You're viewing the static files some other way (e.g. `zensical serve`). Use the container on :8080. |
| Checkboxes are greyed out | Pick a learner name (👤 badge, top right). |
| Build fails with *Content validation failed* | Read the listed file/line and fix the step ID or front matter. |
| `port is already allocated` | `WW_PORT=8081 docker compose up -d` |
| 401 in the browser | Auth is on. Use the credentials from `.env`. |
