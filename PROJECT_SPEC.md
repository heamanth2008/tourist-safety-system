# Small Tourist Safety Monitoring and Incident Response System — Master Specification

## 0. Role and Working Rules
- Build a production-quality MVP in Django 5.x + vanilla JavaScript + CSS.
- Build in phases (Phases 0 through 10) stopping at each verification gate.
- No fake functionality or simulated emergency service integration.
- Target environment: Windows 10/11, Python 3.11+, MySQL 8 (with optional local SQLite fallback flag `DB_ENGINE=sqlite`).
- Maintain README.md and requirements.txt.

## 1. Project Summary
A responsive web application improving tourist safety through consented location sharing, SOS alerts, incident reporting, and coordinated emergency response across three interfaces:
1. Tourist Web App
2. Admin Dashboard
3. Response Team Dashboard

## 2. Technology Stack
- Backend: Python 3.11+, Django 5.x, Django REST Framework (JSON, session auth + CSRF)
- Database: MySQL 8 (`tourist_safety_db` via `mysqlclient`, with `DB_ENGINE=sqlite` fallback support)
- Frontend: HTML5, CSS3 (variables, responsive), Vanilla JS (ES6+), Leaflet + OpenStreetMap (CDN), Chart.js (CDN)
- Config: python-dotenv
- Images: Pillow
- Tests: Django TestCase / DRF APITestCase

## 3. User Roles
- TOURIST, ADMIN, RESPONSE_TEAM (Custom User model)

## 4. Apps & Project Structure
- `accounts`: Custom User, auth, role-based redirects, password reset
- `tourists`: TouristProfile, EmergencyContact
- `locations`: Location, SharingSession, purge command
- `incidents`: Incident, IncidentCategory, StatusHistory
- `emergency`: SOSAlert (linked to Incident, idempotency key)
- `teams`: ResponseTeam, IncidentAssignment, ResponseNote
- `notifications`: Central Notification service
- `analytics`: DB-driven stats, reports, CSV export
- `core`: AuditLog, permissions, mixins, static landing/info pages

## 5. Status Lifecycle
`PENDING` -> `ACKNOWLEDGED` -> `ASSIGNED` -> `RESPONDING` -> `RESOLVED` -> `CLOSED` (plus `CANCELLED` by tourist when PENDING/ACKNOWLEDGED).
