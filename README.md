# AssetTrack for RSP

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
asset_management/   Django project settings and root URLs
assets/
  models.py         Data models (assets, departments, transfers, consumables, logs, OTPs)
  views.py          Pages and JSON endpoints
  forms.py          Form definitions and validation
  utils.py          Charts, exports, QR/PDF generation, bulk import helpers
  webauthn_utils.py ES256 passkey verification
  templates/        Dashboard, app pages, and authentication screens
  static/assets/img/Brand artwork
  management/commands/seed_assets.py   Optional CLI demo seeding
requirements.txt    Python dependencies
.env.example        Configuration template
```

---

## Checks and tests

```bash
python manage.py check
python manage.py test
```

## Getting help

Inside the app, click the **?** button in the top bar (or press `?`) for a quick guide to adding
assets, scanning labels and requesting transfers. For account or access issues, ask your
department coordinator.
