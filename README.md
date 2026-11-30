# Tourist Safety Monitoring and Incident Response System

A production-quality responsive web application that improves tourist safety through consented location sharing, emergency SOS distress alerts, incident reporting, and coordinated field response across three dedicated interfaces:
1. **Tourist Web Portal** — Profile, emergency contacts, consented GPS tracking, SOS distress button, incident filing, notifications.
2. **Admin Command Center** — Incident queue with multi-filters, live map monitoring, team dispatching, real-time analytics, and immutable audit logs.
3. **Response Team Dashboard** — Field unit dispatches, data-minimized incident briefings, status lifecycle transitions, and operational notes.

---

## 🚨 Honesty & Safety Notice
**Critical Principle:** This platform is an incident coordination tool. An in-app alert or incident report is not the same as confirmed emergency assistance. In any life-threatening situation, travelers must always call their host country's local emergency services directly (e.g. **112 / 911 / 100**).

---

## 🛠️ Technology Stack
| Layer | Component |
| :--- | :--- |
| **Backend** | Python 3.11+, Django 5.x / 6.x |
| **API** | Django REST Framework (JSON, session auth + CSRF) |
| **Database** | MySQL 8 (`tourist_safety_db`, utf8mb4 via `mysqlclient`, with `DB_ENGINE=sqlite` fallback) |
| **Maps** | Leaflet + OpenStreetMap CDN tiles |
| **Charts** | Chart.js 4.x CDN (100% computed from database records) |
| **Config & Imaging** | `python-dotenv`, `Pillow` |

---

## 🚀 Quickstart & Windows Setup (PowerShell)

### 1. Clone & Enter Project Root
```powershell
cd "c:\projects\tourist SOS"
```

### 2. Virtual Environment Setup
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```
*Note: `mysqlclient` pre-built wheels are installed automatically on Windows x64. If MySQL is not running on your machine, `DB_ENGINE=sqlite` in `.env` provides an immediate zero-friction local fallback.*

### 4. Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Default `.env` configuration:
```env
DEBUG=True
SECRET_KEY=tourist-safety-local-dev-secret-key-at-least-50-characters-long-safe
ALLOWED_HOSTS=127.0.0.1,localhost
DB_ENGINE=sqlite   # Or 'mysql' when MySQL 8 daemon is active
DB_NAME=tourist_safety_db
DB_USER=root
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=3306
LOCATION_RETENTION_DAYS=30
INCIDENT_LOCATION_RETENTION_DAYS=90
```

### 5. Apply Database Migrations
```powershell
python manage.py makemigrations
python manage.py migrate
```

### 6. Seed Demonstration Data (Development Only)
Populate realistic demo records (1 admin, 2 response teams, 3 tourists, active GPS sessions, and incidents in varied statuses):
```powershell
python manage.py seed_demo_data
```
**Demo Credentials:**
- **Admin Portal:** `admin@example.com` / `AdminPass123!`
- **Response Team Alpha:** `team.alpha@responder.local` / `TeamAlpha123!` (North Sector Alpha Rescue - Available)
- **Response Team Bravo:** `team.bravo@responder.local` / `TeamBravo123!` (Coastal Patrol Bravo - Busy)
- **Tourist 1:** `emma.tourist@example.com` / `TouristPass123!` (Active GPS sharing)
- **Tourist 2:** `carlos.tourist@example.com` / `TouristPass123!` (Active SOS alert)
- **Tourist 3:** `yuki.tourist@example.com` / `TouristPass123!`

### 7. Run Test Suite
```powershell
python manage.py test
```
*Runs all 29 automated test cases covering model integrity, rate limiting, permission gating, data minimization, and analytics matching.*

### 8. Start Development Server
```powershell
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser.

---

## 🔒 Security & Location Privacy (Sections 9 & 10)
- **Consented Tracking:** Geolocation coordinates are never collected without explicit consent via an active `SharingSession`. Tracking terminates immediately when stopped or when the browser tab is closed.
- **Data Minimization:** Response teams receive strictly data-minimized records (tourist name, phone, incident description, coordinates). Tourist email, full profile, and unrelated tourist data are completely restricted on the server.
- **Retention & Purging:** Automated retention policy executes via:
  ```powershell
  python manage.py purge_old_locations
  ```
  Purges location points older than `LOCATION_RETENTION_DAYS` (30 days), retaining incident/SOS coordinates up to `INCIDENT_LOCATION_RETENTION_DAYS` (90 days).
- **Idempotent Emergency SOS:** Submitting SOS alerts includes a cryptographic UUID (`client_request_id`). Retrying on network failure retrieves the existing record with zero duplicate entries.
- **Audit Logging:** Administrative operations, user activations, team dispatches, status transitions, and CSV exports are written to the `AuditLog` table.

---

## 💾 MySQL Backup & Restore Instructions
To backup the MySQL database:
```powershell
mysqldump -u root -p tourist_safety_db > backup_tourist_safety.sql
```
To restore from backup:
```powershell
mysql -u root -p tourist_safety_db < backup_tourist_safety.sql
```

---

## 📋 Production Deployment Checklist
1. Set `DEBUG=False` and configure strong `SECRET_KEY` in `.env`.
2. Configure fully-qualified domain names in `ALLOWED_HOSTS`.
3. Set `DJANGO_SETTINGS_MODULE=tourist_safety.settings_prod`.
4. Run `python manage.py collectstatic --noinput`.
5. Verify SSL/TLS certificates and enforce `SECURE_SSL_REDIRECT=True`.
6. Configure scheduled cron job for location purging:
   ```bash
   0 3 * * * /path/to/venv/bin/python /path/to/manage.py purge_old_locations
   ```
