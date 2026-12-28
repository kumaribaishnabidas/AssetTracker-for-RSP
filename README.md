# Asset Tracker for RSP

Asset Tracker for RSP is an internal asset-management application for teams that need a reliable record of organisational equipment, its location, department, current status, and maintenance history.

It is intended for RSP administrators, department coordinators, staff members, and employees who need to look up assigned equipment. The application replaces scattered asset records with a shared register and an auditable workflow for changes, transfers, and stock adjustments.

## What the application supports

- **Asset register:** create, edit, view, search, filter, and track assets by identifier, category, status, department, location, warranty, and maintenance date.
- **Asset history:** record asset changes and show activity logs.
- **QR labels and scanning:** print single or selected QR labels, scan QR codes in supported browsers, or use manual lookup.
- **Bulk operations:** import CSV/XLSX asset data and apply status changes to selected assets.
- **Maintenance:** identify overdue work and upcoming maintenance.
- **Department transfers:** submit transfer requests and allow authorised users to resolve them.
- **Consumables:** track stock quantities, reorder thresholds, and adjustments.
- **Recycle bin:** soft-delete assets and restore them without removing their records.
- **Notifications:** view personal and broadcast notifications and mark them as read.
- **Reports:** department summaries, budget reporting, utilisation reporting, activity history, and CSV, Excel, or PDF exports.
- **Authentication and roles:** React registration, password plus email OTP sign-in, passkey plus email OTP sign-in, self-service contact profile updates, and role-based permissions.

New self-service registrations receive the **VIEWER** role. Staff and administrators have additional write permissions; destructive asset actions and selected approval actions are restricted to administrators.

## User interfaces

The repository currently contains two user interfaces. They share the Django application and data layer, but they do not yet have feature parity.

| Interface | Entry point | Current role |
| --- | --- | --- |
| Django templates | `/legacy-dashboard/` and existing legacy routes | Compatibility interface retained for remaining recovery and administration workflows |
| React single-page app | `/` redirects to `/app/` | Primary interactive interface for dashboard, assets, transfers, consumables, notifications, maintenance, reports, activity, registration, profile, QR labels, scanning and imports |

The React app is the recommended direction for the primary user experience. The Django templates should remain available until the missing React workflows have been migrated and verified.

## Architecture

The Django application owns authentication, permissions, business rules, persistence, and the REST API. The React application calls the versioned API. The server-rendered Django pages remain a second presentation layer.

```mermaid
flowchart TD
    Employee[Employee or coordinator] --> React[React SPA /app]
    Employee --> DjangoUI[Django templates /]
    React --> API[Django REST Framework API]
    DjangoUI --> Views[Django views]
    API --> Services[Application logic and permissions]
    Views --> Services
    Services --> DB[(PostgreSQL or configured database)]
    Services --> Jobs[Celery tasks]
    Jobs --> Broker[(Redis when enabled)]
```

## Technology

- **Backend:** Python, Django, Django REST Framework
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS
- **Authentication:** Django sessions, DRF token authentication with email OTP verification, and WebAuthn passkeys
- **Database:** PostgreSQL for hosted deployment; the configured Django database can be used for local development
- **Background processing:** Celery, with Redis where asynchronous workers are enabled
- **Deployment:** Docker; Render Blueprint configuration is included in `render.yaml`

## Run locally

You need Python 3.11 or newer and Node.js/npm.

1. Create and activate a Python virtual environment.
2. Install backend dependencies and apply migrations:

   ```bash
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

3. In a second terminal, build or run the React application:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

The Django application is available at `http://127.0.0.1:8000/`. The React development server is available at the Vite URL printed by npm and proxies API requests to Django according to `vite.config.ts`.

### Optional demo data

Dashboard requests do not create demo assets. If a development database needs sample records, seed them explicitly:

```bash
python manage.py seed_assets --count 50
```

This command adds demo records; it does not run automatically when a user opens the dashboard.

## Authentication and access

- New registrations are assigned the **VIEWER** role.
- **VIEWER** accounts can read permitted data but cannot create or modify assets.
- **STAFF** and **ADMIN** accounts can perform permitted write operations.
- **ADMIN** privileges are required for destructive asset actions and selected transfer-resolution operations.
- The React/API sign-in flow validates the password first, then requires email OTP verification before issuing an API token.
- Basic authentication is disabled for the API.
- The Django browser login can use email OTP when `ASSETTRACK_ENABLE_2FA_OTP` is enabled.
- Passkey registration and authentication use the WebAuthn library and configured RP ID and origin.
- Face sign-in and face enrolment have been removed. Existing legacy descriptor values are not used for authentication and have not been automatically deleted.

For production passkeys, configure the correct `WEBAUTHN_RP_ID` and `WEBAUTHN_ORIGIN` for the deployed hostname. Configure SMTP before relying on email OTP delivery.

## REST API

The versioned API is mounted at `/api/v1/`. Interactive API documentation is available at `/api/docs/` when the application is running.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/v1/auth/token/` | Validate password and begin the email OTP step |
| `POST /api/v1/auth/token/verify/` | Verify email OTP and issue the API token |
| `GET /api/v1/auth/passkey/register/options/` | Begin passkey registration (authenticated) |
| `POST /api/v1/auth/passkey/register/verify/` | Verify and save a passkey (authenticated) |
| `GET /api/v1/auth/passkey/login/options/` | Begin passkey sign-in for an Employee ID |
| `POST /api/v1/auth/passkey/login/verify/` | Verify passkey and begin mandatory email OTP |
| `/api/v1/assets/` | Asset register, filters, exports, bulk status updates, and recycle-bin actions |
| `/api/v1/asset-logs/` | Asset activity history |
| `/api/v1/departments/` | Department data |
| `/api/v1/employees/` | Employee profile data, subject to permissions |
| `/api/v1/transfer-requests/` | Transfer request workflow |
| `/api/v1/consumables/` | Consumables and stock adjustments |
| `/api/v1/notifications/` | User-visible notifications and read actions |
| `GET /api/v1/dashboard/stats/` | Dashboard statistics |
| `GET /api/v1/maintenance/overview/` | Maintenance and warranty overview |
| `GET /api/v1/reports/overview/` | Department, budget and utilisation reports |
| `GET /api/v1/asset-logs/export-csv/` | Export filtered activity history as CSV |
| `POST /api/v1/assets/import/` | CSV/XLSX bulk import (STAFF/ADMIN) |
| `POST /api/v1/assets/scan/` | Record an authenticated asset lookup |
| `POST /api/v1/auth/register/` | Create a VIEWER account |
| `GET/PATCH /api/v1/profile/me/` | Read or update the current employee's contact profile |
| `GET /api/v1/realtime/events/` | One JSON dashboard snapshot per request |

The React dashboard refreshes its snapshot on a 30-second polling interval. The realtime endpoint returns a normal JSON response; it does not keep a streaming connection open.

## Configuration

Copy `.env.example` to `.env` for local configuration and set deployment values in the hosting provider's environment settings.

Review these settings before a shared or public deployment:

- `DJANGO_SECRET_KEY`: use a unique secret; never commit it.
- `DJANGO_DEBUG`: set to `False` in production.
- `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`: set the deployed hostnames.
- `DATABASE_URL` / database settings: point to the intended persistent database.
- `DJANGO_EMAIL_*` and `DJANGO_DEFAULT_FROM_EMAIL`: configure real email delivery for OTP and password-reset flows.
- `ASSETTRACK_SITE_BASE_URL`: set the public base URL used when generating QR links.
- `WEBAUTHN_RP_ID` and `WEBAUTHN_ORIGIN`: set values matching the public passkey domain.

Never commit `.env`, database credentials, SMTP passwords, or production secret keys.

## Screenshots

Add current screenshots to `docs/screenshots/` when the deployment is ready:

- Dashboard overview — `docs/screenshots/dashboard.png`
- Asset register and filters — `docs/screenshots/assets.png`
- Asset detail and activity history — `docs/screenshots/asset-detail.png`
- Transfers and consumables — `docs/screenshots/workflows.png`

These are placeholders; no screenshot files are included yet.

## Tests and quality checks

Run the backend checks from the repository root:

```bash
python manage.py check
python -m pytest
ruff check assets asset_management tests
```

Run the React production build:

```bash
cd frontend
npm run build
```

The GitHub Actions workflow runs backend lint/checks/tests and the frontend build for pull-request and branch updates.

## Deployment

A Dockerfile and Render Blueprint are included. The Blueprint uses manual deployment (`autoDeploy: false`). Review `render.yaml` and the environment variables before creating or updating a hosted service. Confirm the database is persistent, SMTP is configured, the public host is correct for CSRF and WebAuthn, and production secrets are stored in the host rather than in Git.

Do not treat a successful build as proof that a production deployment is healthy. After deployment, verify sign-in/OTP delivery, asset creation and updates, permissions, database persistence, QR links, and background tasks against the live service.

## Current limitations

- The React SPA now covers the principal employee workflows, including registration, profile updates, asset editing, bulk import, QR scanning/printing, maintenance, department/budget/utilisation reports, and activity history. Password recovery still uses Django's built-in reset pages, while role promotion and department configuration remain in Django admin. Keep the server-rendered templates until those remaining workflows and the live deployment are verified.
- The React passkey flow requires WebAuthn-compatible browser support and a correctly configured production origin/RP ID. Email OTP remains mandatory after passkey verification. New QR codes open the React asset register; QR images already stored in existing records are not automatically regenerated.
- Password recovery still uses Django's built-in password-reset views and templates. Administrative role promotion and department configuration remain in Django admin; these are intentionally retained until equivalent React administration is designed and verified.
- Email OTP depends on a correctly configured mail provider. Console email is suitable only for local development.
- Passkeys require the deployed origin and RP ID to be configured correctly.
- The current Render Blueprint does not configure persistent media storage. Profile photos and generated QR/barcode files use Django's media storage and need a persistent disk or object-storage backend before relying on them in production.
- The project includes deployment configuration, but each deployment still requires environment configuration and post-deploy verification.

## Project structure

```text
asset_management/       Django settings, root URLs, and Celery configuration
assets/
  views/                Django views split by responsibility
    auth.py
    assets.py
    transfers.py
    consumables.py
    reports.py
  api_views.py          REST API views
  models.py             Data models
  serializers.py        API serialization and validation
  forms.py              Django forms
  utils.py              QR, exports, reporting, import, and OTP helpers
  templates/            Server-rendered pages
frontend/
  src/pages/            React route pages
tests/                  Backend regression and workflow tests
Dockerfile              Multi-stage application image
docker-compose.yml      Local multi-service setup
render.yaml             Render deployment blueprint
```
