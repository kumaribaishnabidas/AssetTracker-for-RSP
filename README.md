# Asset Tracker for RSP

**Live app:** [https://assettracker-rsp.onrender.com/app/](https://assettracker-rsp.onrender.com/app/) ·
**Django UI:** [https://assettracker-rsp.onrender.com/](https://assettracker-rsp.onrender.com/) ·
**API docs:** [https://assettracker-rsp.onrender.com/api/docs/](https://assettracker-rsp.onrender.com/api/docs/)

A practical, human-friendly asset register for the RSP team. It keeps one trustworthy record of
every item the organisation owns — who has it, where it is, when it was bought, and when it next
needs care.

Built with Django, with QR-code labels, maintenance reminders, department transfers, bulk import,
consumable stock tracking, and plain-language reports.

---

## What you can do

| Area | What it helps with |
| --- | --- |
| **Asset register** | Add, edit, search and filter assets; see purchase details, depreciation, warranty and useful-life progress; soft-delete with a restoreable recycle bin. |
| **QR labels & scanning** | Every asset gets a QR label you can print. Scan it from a phone or use the camera/manual entry on the Scan page to open the item's full history. Optional barcode labels as an alternative. |
| **Maintenance** | Track service dates, notes and overdue items; see a 30-day plan, on-time servicing trends, and asset condition on the dashboard. |
| **Department transfers** | Request a move between departments and let the receiving coordinator approve or decline it, so custody is always clear. |
| **Consumables** | Keep an eye on shared supplies with low-stock alerts on the dashboard. |
| **Reports & exports** | Department summary, budget / cost-centre view, utilisation overview, activity log, and CSV / Excel / PDF exports. |
| **Accounts & sign-in** | Employee ID + email + password login, optional 6-digit email code, self-service registration, profiles, and convenience passkey / face sign-in options. |
| **Everyday comforts** | Light and dark themes, English / Hindi / Odia navigation labels, IST clock, notification centre, keyboard shortcuts (`/` to search, `?` for help), and a mobile-friendly layout. |

---

## Getting started

You'll need Python 3.11+ (3.14 works too).

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open **http://127.0.0.1:8000/**. New team members can create an account at `/register/` and
then sign in at `/login/`. The first visit to the dashboard seeds a small set of sample assets so
the charts have something to show; you can switch that off with `ASSETTRACK_DAILY_SEED_COUNT=0`.

---

## Configuration

All settings are read from environment variables, so the same code works on a laptop, an office
LAN server, or a hosted deployment without editing Python files.

Copy `.env.example` to `.env` and set the values that apply to you:

```bash
cp .env.example .env
```

The ones worth reviewing before sharing AssetTrack with the team:

| Setting | Why it matters |
| --- | --- |
| `DJANGO_SECRET_KEY` | Generate a fresh random key for any non-local deployment. |
| `DJANGO_DEBUG` | Set to `False` outside local development. |
| `DJANGO_ALLOWED_HOSTS` | Add the hostname or LAN IP people will actually open. |
| `ASSETTRACK_SITE_BASE_URL` | Encoded into printed QR codes — set this to the real hostname/IP so scanned labels resolve on any device, not just `localhost`. |
| `DJANGO_EMAIL_BACKEND` | The default `console` backend prints password-reset links and login codes to the terminal. Configure SMTP for real delivery. |
| `ASSETTRACK_HIDE_DEMO_OTP` | Set to `True` once real email works, to stop the code appearing on screen. |
| `DJANGO_SECURE_SSL_REDIRECT`, `*_COOKIE_SECURE` | Turn on when serving over HTTPS. |

`python-dotenv` loads `.env` automatically when installed. Your host can also supply these as
plain environment variables. **Never commit `.env`.**

---

## A note on sign-in extras

Employee ID + password (with optional email OTP) is the primary sign-in method and always works
as a fallback. Two convenience options sit alongside it:

- **Passkeys** use real ES256 / P-256 cryptographic verification (`assets/webauthn_utils.py`) built
  on `cryptography` alone. Scope is deliberately focused: ES256 only, no attestation trust-chain
  validation, best-effort signature-counter checks. Fine for an internal convenience login; use a
  vetted WebAuthn library if you need to support untrusted external devices.
- **Face sign-in** uses `face-api.js` in the browser and sends only a numeric 128-value descriptor —
  never the photo. Matching uses a simple distance threshold, so treat it as a convenience feature
  rather than hardened biometric access control.

Both are optional and can be ignored entirely if your team prefers passwords and email codes.

---

## Project layout

```text
asset_management/   Django settings, root URLs, Celery app
assets/
  models.py         Data models (assets, departments, transfers, consumables, logs, OTPs)
  views.py          Server-rendered pages, auth, OTP, passkeys
  api_views.py      DRF ViewSets, token auth, dashboard stats, SSE realtime endpoint
  api_urls.py       Versioned REST routes mounted at /api/v1/
  serializers.py    DRF serializers and validation
  forms.py          Form definitions and validation
  utils.py          Charts, exports, QR/PDF generation, bulk import, OTP helpers
  tasks.py          Celery tasks (notifications, maintenance/warranty checks, digest email)
  webauthn_utils.py ES256 passkey verification
  templates/        Dashboard, app pages, and authentication screens
frontend/           React 19 + TypeScript + Vite + Tailwind single-page app
tests/              Pytest suite (auth, OTP, REST API, workflows, realtime)
Dockerfile          Multi-stage build (React build + Django/Gunicorn)
docker-compose.yml  Web + PostgreSQL + Redis + Celery worker + Celery beat
render.yaml         One-click Render blueprint (web service + PostgreSQL)
```

---

## REST API (`/api/v1/`)

Authentication supports DRF tokens (`POST /api/v1/auth/token/` with `username`/`password`) as well
as session and basic auth. Role rules: `VIEWER` reads; `STAFF` creates/updates; `ADMIN` also
deletes and resolves transfers (asset deletion is a soft delete to the recycle bin).

| Endpoint | Methods | Notes |
| --- | --- | --- |
| `/api/v1/auth/token/` | POST | Exchange credentials for a token |
| `/api/v1/assets/` | GET, POST | Search `?search=`, filter `?status=`, `?category=`, `?department=` |
| `/api/v1/assets/{asset_id}/` | GET, PATCH, PUT, DELETE | Updates write audit logs atomically |
| `/api/v1/asset-logs/` | GET | Audit trail, filter `?asset=` |
| `/api/v1/departments/` | GET, POST, PUT, PATCH, DELETE | ADMIN write |
| `/api/v1/employees/` | GET | Staff/Admin see all; others see themselves |
| `/api/v1/transfer-requests/` | GET, POST | Create captures `from_department` and `requested_by` |
| `/api/v1/transfer-requests/{id}/approve/` | POST | ADMIN only; atomic department move + log + notification |
| `/api/v1/transfer-requests/{id}/reject/` | POST | ADMIN only; accepts `rejection_reason` |
| `/api/v1/consumables/` | GET, POST, PATCH, DELETE | `?low_stock=1` filters low stock |
| `/api/v1/consumables/{id}/adjust/` | POST | `{ "delta": -2 }`, quantity can never go negative |
| `/api/v1/notifications/` | GET | Broadcast + addressed to current user |
| `/api/v1/notifications/{id}/read/` | POST | Mark as read |
| `/api/v1/dashboard/stats/` | GET | Counts, value, overdue, warranty, low stock |
| `/api/v1/realtime/events/` | GET | Server-Sent Events stream; `?once=1` returns one JSON snapshot |

Interactive docs: **`/api/docs/`** (OpenAPI schema at `/api/schema/`).

### Realtime

`/api/v1/realtime/events/` streams `text/event-stream` `snapshot` events with live counts, recent
activity and unread notifications (heartbeat every 5s, reconnects after ~5 min). The React dashboard
consumes it with `fetch()` streaming so the `Token` header is sent, and falls back to 30-second
polling of `?once=1`.

### React frontend (`/app/`)

The React app lives in `frontend/` and is served by Django at **`/app/`** after `npm run build`
(assets under `/static/`). For local development:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api and /media to :8000
```

---

## Email & login OTP

Login uses optional email 2FA (`ASSETTRACK_ENABLE_2FA_OTP=True`). With the default console backend
the 6-digit code is printed in the server terminal and (when `ASSETTRACK_HIDE_DEMO_OTP=False`)
shown on screen. For real inbox delivery set in `.env`:

```env
DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
DJANGO_EMAIL_HOST=smtp.gmail.com
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_HOST_USER=your-email@gmail.com
DJANGO_EMAIL_HOST_PASSWORD=your-16-char-gmail-app-password
DJANGO_EMAIL_USE_TLS=True
DJANGO_DEFAULT_FROM_EMAIL=AssetTrack <your-email@gmail.com>
ASSETTRACK_HIDE_DEMO_OTP=True
```

Codes are hashed, expire after 5 minutes, allow 5 attempts, and requests are rate-limited to 3 per
hour per user. Login attempts are throttled (10 failures per 15 minutes per IP + employee ID).
Face sign-in is disabled when `DEBUG=False` unless `ASSETTRACK_ALLOW_FACE_LOGIN=True`.

---

## Background jobs (Celery + Redis)

`assets/tasks.py` defines `generate_notifications_task`, `check_maintenance_task`,
`check_warranty_task`, `send_notification_email`, `send_maintenance_digest_task`, scheduled by
Celery Beat (`CELERY_BEAT_SCHEDULE`). Set `CELERY_TASK_ALWAYS_EAGER=True` to run tasks without a
Redis server (used on single-service hosting). With Redis:

```bash
celery -A asset_management worker -l info
celery -A asset_management beat -l info
```

---

## Checks and tests

```bash
python manage.py check
python -m pytest
ruff check assets asset_management tests
```

Frontend type-check + production build:

```bash
cd frontend
npm run build
```

CI runs Ruff, Django checks, Pytest and the frontend build on every push (`.github/workflows/ci.yml`).

---

## Docker & deployment

```bash
docker compose up --build
```

Starts PostgreSQL, Redis, the Gunicorn web service (with React built into the image), a Celery
worker and Celery Beat. Open `http://localhost:8000/` (Django UI) and `http://localhost:8000/app/`
(React SPA).

To publish on Render: create a new Blueprint from this repository (`render.yaml` provisions a free
PostgreSQL database and a Docker web service) and fill in the SMTP values in the service's
environment settings. `DATABASE_URL` and `RENDER_EXTERNAL_HOSTNAME` are detected automatically.

## Getting help

Inside the app, click the **?** button in the top bar (or press `?`) for a quick guide to adding
assets, scanning labels and requesting transfers. For account or access issues, ask your
department coordinator.
