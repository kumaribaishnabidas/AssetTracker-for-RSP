# AssetTrack — Digital Asset Management System

A Django-based asset tracking system built during a vocational training project, covering
registration, QR-code tracking, maintenance & warranty scheduling, department transfers,
bulk import, and dashboard analytics.

## Quick Start

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install django pillow qrcode reportlab openpyxl pandas cryptography
pip install python-barcode   # optional — enables barcode labels as a QR alternative

python manage.py makemigrations assets
python manage.py migrate
python manage.py createsuperuser   # creates your first login + a matching profile via /register/ is easier

python manage.py runserver 0.0.0.0:8000
```

Then visit `http://127.0.0.1:8000/register/` to create your first employee account, and
sign in at `/login/`. The dashboard will automatically seed ~50 demo assets on first load,
and +100 more once per day after that (see `settings.DAILY_SEED_COUNT`).

## Important settings to review before deploying (`asset_management/settings.py`)

- **`SITE_BASE_URL`** — set this to the actual hostname/IP your team will use (e.g.
  `http://192.168.1.50:8000`) so printed QR codes resolve correctly from any device on
  the network, not just `localhost`.
- **`EMAIL_BACKEND`** — currently the console backend (password-reset emails print to the
  terminal). Point this at real SMTP settings before relying on "Forgot password" in production.
- **`REMEMBER_ME_SESSION_SECONDS`**, **`BULK_UPLOAD_MAX_ROWS`**, **`DAILY_SEED_COUNT`** —
  tune as needed.

## ⚠️ Features that are functional prototypes, not production-hardened

- **Passkey (WebAuthn) sign-in** now performs **real cryptographic verification** — a genuine
  ECDSA/P-256 (ES256) signature check via `assets/webauthn_utils.py`, built with only the
  `cryptography` package (no internet access was available to install a dedicated WebAuthn
  library). Deliberate, documented scope limits: ES256 only, no attestation trust-chain
  validation, best-effort signature-counter handling. Read the module docstring before
  relying on this for anything beyond an internal convenience login. For untrusted/external
  devices, swap in a vetted library (`py_webauthn`, `django-passkeys`).
- **Face sign-in** now uses **real face-api.js** (loaded from a CDN) computing an actual
  128-d face descriptor in the browser — no raw images are ever sent to the server, only the
  numeric vector. Still a demonstration-grade matcher (fixed Euclidean-distance threshold);
  validate false-accept/false-reject rates before relying on it beyond a convenience login.
- Both sit **alongside**, not instead of, the normal Employee ID + password login (with
  optional email OTP second factor — see below), so there is always a secure fallback.
- **Two-factor login (email OTP)**: `ENABLE_2FA_OTP = True` by default. Uses a hand-rolled,
  hashed, 5-minute-expiry code — no third-party OTP library. The console email backend means
  the code currently prints to your terminal, not a real inbox; the login page also echoes it
  directly for demo convenience — **remove that line in `views.login_view` once you configure
  real SMTP**, or set `ENABLE_2FA_OTP = False` to disable the extra step entirely.
- **Barcode labels**: `Asset.generate_barcode()` requires `pip install python-barcode`. If
  it's not installed, the app simply skips barcode generation and QR remains the primary
  identifier — no error, no crash.
- **Language toggle (EN/HI/OD)**: covers the main navigation labels via a client-side
  dictionary (`base.html`), not the full app text. Extending it to every page would mean
  wiring up Django's full `{% trans %}` / `.po` file pipeline, which needs `gettext` tooling
  this sandbox didn't have — a natural next step if full localisation is required.

## New in this round

- Depreciation tracker, warranty alerts, department-wise summary, budget/cost-centre report,
  asset utilization heatmap, activity/audit log (filterable + CSV export), consumables /
  low-stock tracker with dashboard alerts, in-app Notification Center, soft-delete +
  Recycle Bin, barcode-as-alternative-to-QR, and Excel (.xlsx) export.
- New required packages: `pip install python-barcode` (optional, for barcodes) — everything
  else (openpyxl, cryptography, pandas) was already in the original requirements.


## Project layout

See the in-app "Bulk Import" help text for the expected CSV/XLSX columns, and
`assets/utils.py` for the PDF/CSV export and dashboard chart logic.
