# System Architecture & Implementation Plan: Tourist Safety Monitoring and Incident Response System

## 1. Executive Summary & Core Architectural Patterns
- **Role Isolation**: Strict server-side object-level and role-level filtering using dedicated permission classes (`IsTourist`, `IsAdminRole`, `IsResponseTeam`, `IsAssignedTeamOrAdmin`). Unassigned objects return HTTP 404 rather than 403 to avoid information disclosure.
- **Data Minimization**: Response team views query only assigned incidents and authorized contact details (tourist name, phone, incident location, description).
- **Atomic SOS & Idempotency**: SOS creation encapsulates linked Incident generation, admin notification dispatch, and audit logging inside a single `transaction.atomic()`. Unique `client_request_id` (UUID) ensures network retry idempotency.
- **Consent-Driven Geolocation**: Web geolocation API runs only while sharing session is active on an open browser tab. Throttled at 30-second intervals or significant delta movements.
- **Auditing & Lifecycle**: Strict transition state machine enforces `PENDING -> ACKNOWLEDGED -> ASSIGNED -> RESPONDING -> RESOLVED -> CLOSED` (and `CANCELLED` exclusively by tourist on `PENDING/ACKNOWLEDGED`). Every transition logs `StatusHistory` and `AuditLog`.

---

## 2. Model Relationship Architecture (Mermaid)

```mermaid
erDiagram
    User ||--o| TouristProfile : "1-to-1"
    User ||--o| ResponseTeam : "1-to-1"
    User ||--o{ Notification : "receives"
    User ||--o{ AuditLog : "initiator"
    
    TouristProfile ||--o{ EmergencyContact : "has contacts"
    User ||--o{ Location : "records position"
    User ||--o{ SharingSession : "owns sessions"
    
    User ||--o{ Incident : "reports"
    Incident ||--o| SOSAlert : "linked 1-to-1"
    Incident ||--o{ IncidentAssignment : "assigned to"
    Incident ||--o{ StatusHistory : "lifecycle trail"
    Incident ||--o{ ResponseNote : "internal notes"
    
    ResponseTeam ||--o{ IncidentAssignment : "receives assignments"
    ResponseTeam ||--o{ ResponseNote : "writes notes"
```

---

## 3. Detailed Component Plan by Phase

### Phase 1 — Foundation & Base Setup
- **Tasks**:
  1. Initialize Python virtual environment / requirements (`Django>=5.0`, `djangorestframework`, `mysqlclient`, `Pillow`, `python-dotenv`).
  2. Configure `tourist_safety/settings.py` supporting `.env` with MySQL default (`tourist_safety_db`, utf8mb4) and fallback toggle (`DB_ENGINE=sqlite`).
  3. Implement custom User model (`accounts.User`) with email authentication and roles (`TOURIST`, `ADMIN`, `RESPONSE_TEAM`) before initial migration.
  4. Scaffold all 9 apps (`accounts`, `tourists`, `locations`, `incidents`, `emergency`, `teams`, `notifications`, `analytics`, `core`).
  5. Setup root `base.html`, design system CSS variables (`#0B1F3A`, `#D32F2F`, `#F57C00`, `#2E7D32`, `#1565C0`), responsive navigation, landing page (`landing.html`), and health check endpoint.
- **Verification Gate**: `python manage.py runserver` serves landing page cleanly; initial migrations apply without errors.

### Phase 2 — Authentication & Role Permissions
- **Tasks**:
  1. Build tourist registration with atomic creation of User + TouristProfile + primary EmergencyContact.
  2. Implement Login/Logout with session auth, rate limiting counter (5 attempts -> 15 min temporary lockout), and role-based redirect (`/tourist/dashboard/`, `/panel/dashboard/`, `/response/dashboard/`).
  3. Implement password reset flow (console backend for development).
  4. Write reusable role decorators and DRF permissions (`IsTourist`, `IsAdminRole`, `IsResponseTeam`).
  5. Add unit and integration tests for role gating and lockout.
- **Verification Gate**: All 3 roles log in, land on their respective dashboards, and are blocked with 403/404 when trying to access other roles' paths.

### Phase 3 — Tourist Profile & Contacts
- **Tasks**:
  1. Implement `TouristProfile` editing (photo upload validation: <=2MB, JPEG/PNG).
  2. Implement `EmergencyContact` CRUD views and API, enforcing strictly at most one primary contact.
  3. Design tourist dashboard card layout with active status summary and contact widgets.
- **Verification Gate**: Tourist can update profile, add/edit/delete emergency contacts, and toggle primary contact seamlessly.

### Phase 4 — GPS Location Sharing
- **Tasks**:
  1. Implement `SharingSession` model and start/stop endpoints.
  2. Build Leaflet + OpenStreetMap interface on `/tourist/location/` with `watchPosition` tracking, throttle logic (30s), accuracy circles, and explicit stop triggers.
  3. Server validation for coordinates (lat [-90,90], lon [-180,180], accuracy >=0, reject if session inactive).
  4. Add retention settings (`LOCATION_RETENTION_DAYS`, `INCIDENT_LOCATION_RETENTION_DAYS`) and management command `purge_old_locations`.
  5. Build privacy policy page (`privacy.html`).
- **Verification Gate**: Sharing works only when active session exists; stops immediately upon clicking Stop Sharing or closing session.

### Phase 5 — Incidents, SOS Core & Notification Engine
- **Tasks**:
  1. Implement central `notify(user, title, message, notification_type, related_incident=None)` service.
  2. Create `Incident` model, types, and reporting form with manual location + map pin fallback and file attachment limits (<=5MB).
  3. Implement state machine module (`core/lifecycle.py`) enforcing allowed transitions and writing `StatusHistory` + `AuditLog`.
  4. Build high-reliability SOS flow: 2-second hold/confirm modal, fresh GPS attempt (8s timeout) with manual/stale fallback, idempotent submit with `client_request_id`, 60-second duplicate active SOS guard.
  5. Build live status timeline page with 5-10s polling for tourist and cancellation support for PENDING/ACKNOWLEDGED.
- **Verification Gate**: SOS creates 1 alert + 1 incident atomically; duplicate submit with same UUID returns existing record without duplicate creation.

### Phase 6 — Admin Dashboard & Operations Queue
- **Tasks**:
  1. Build `/panel/dashboard/` and queue views with multi-filter (status, priority, category, date, team) and 10s polling.
  2. Visual priority badge & unacknowledged SOS alert highlights.
  3. Detail view with Leaflet map, location age indicator, status timeline, and team assignment modal.
  4. Tourist & Response Team management (list, search, activate/deactivate, availability status).
  5. Audit log viewer with filters.
- **Verification Gate**: Admin can view live SOS queue, acknowledge, prioritize, assign available team, and view audit trail.

### Phase 7 — Response Team Operations
- **Tasks**:
  1. Build `/response/dashboard/` showing only assigned incidents (strict data minimization).
  2. Implement Accept / Decline actions, status transitions (`RESPONDING`, `RESOLVED`), and internal `ResponseNote` updates.
  3. Map view for assigned incident showing tourist authorized location only.
- **Verification Gate**: Response team member can view only their assigned incident, accept, update status to RESOLVED, and write notes; forbidden access returns 404.

### Phase 8 — Analytics & Real-Time Reports
- **Tasks**:
  1. Implement database aggregation queries for metrics: total incidents, total SOS, average acknowledgment duration, resolution breakdown.
  2. Integrate Chart.js on `/panel/reports/` for incidents by category, by status, and 30-day trends (strictly querying DB records).
  3. Implement secure CSV export for incidents with audit logging.
- **Verification Gate**: Analytics metrics and chart figures match database counts verified via automated tests.

### Phase 9 — Hardening, Accessibility & Full Test Suite
- **Tasks**:
  1. Security review: CSRF headers, session cookie flags, XSS template review, random upload filenames, rate limiting check.
  2. Accessibility (WCAG AA): contrast check, aria-live status regions, keyboard navigation.
  3. Test suite execution: unit tests, permission matrix tests, end-to-end integration flow tests.
  4. Build custom 400, 403, 404, 500 error pages.
  5. Finalize `docs/API.md`, `docs/TEST_PLAN.md`, and `README.md`.
- **Verification Gate**: 100% test suite pass; all role boundaries validated.

### Phase 10 — Deployment Preparation
- **Tasks**:
  1. Configure `settings_prod.py` (or toggle `DEBUG=False` with `ALLOWED_HOSTS`, `SECURE_SSL_REDIRECT`, HSTS, WhiteNoise).
  2. Implement database backup instructions for MySQL and production checklist.
  3. Provide `seed_demo_data` command guardrails (refuses execution when `DEBUG=False`).
- **Verification Gate**: Production configuration verified; clean collectstatic and secure check run.
