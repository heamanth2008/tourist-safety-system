# Tourist Safety REST API Specification

All API endpoints utilize JSON request/response formats, session authentication, and require CSRF token transmission (`X-CSRFToken` header) on state-changing methods.

---

## 1. Authentication Endpoints

### Register Tourist
- **URL:** `POST /auth/register/`
- **Auth:** Public
- **Payload:** `multipart/form-data` (or JSON via API)
  ```json
  {
    "full_name": "Jane Doe",
    "email": "jane@example.com",
    "mobile_number": "+1234567890",
    "password": "StrongPassword123!",
    "confirm_password": "StrongPassword123!",
    "emergency_contact_name": "John Doe",
    "emergency_contact_relationship": "Spouse",
    "emergency_contact_number": "+1987654321",
    "privacy_policy_accepted": true
  }
  ```
- **Response:** `302 Redirect` to `/auth/login/` on web, or `201 Created`

### Login
- **URL:** `POST /auth/login/`
- **Auth:** Public (Rate-limited: 5 failed attempts -> 15 min lockout)
- **Payload:**
  ```json
  {
    "email": "jane@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Response:** `302 Redirect` to role dashboard, sets session cookie.

---

## 2. Tourist Endpoints

### Get / Update Profile
- **URL:** `GET /tourist/api/profile/`, `PUT /tourist/api/profile/`
- **Auth:** `IsTourist`
- **Response:** `200 OK`
  ```json
  {
    "id": 1,
    "email": "jane@example.com",
    "full_name": "Jane Doe",
    "mobile_number": "+1234567890",
    "profile_photo": null,
    "created_at": "2026-11-30T10:00:00Z",
    "emergency_contacts": [...]
  }
  ```

### Emergency Contacts CRUD
- **URL:** `GET|POST /tourist/api/contacts/`
- **URL:** `GET|PUT|DELETE /tourist/api/contacts/<id>/`
- **Auth:** `IsTourist` (Owner only)
- **POST Payload:**
  ```json
  {
    "contact_name": "Emergency Person",
    "relationship": "Parent",
    "phone_number": "+15551234567",
    "is_primary": true
  }
  ```
- **Response:** `201 Created` (automatically clears prior primary)

---

## 3. Location Endpoints

### Start Sharing Session
- **URL:** `POST /api/location/start/`
- **Auth:** `IsTourist`
- **Response:** `201 Created`
  ```json
  {
    "message": "Location sharing session activated.",
    "session": {
      "session_id": "b48c47b1-4c12-4ebf-b67e-fa2dcfd48507",
      "started_at": "2026-11-30T10:05:00Z",
      "is_active": true
    }
  }
  ```

### Upload Location Coordinates
- **URL:** `POST /api/location/share/`
- **Auth:** `IsTourist` (Requires active session)
- **Payload:**
  ```json
  {
    "latitude": 12.9716000,
    "longitude": 77.5946000,
    "accuracy": 12.5,
    "recorded_at": "2026-11-30T10:05:30Z"
  }
  ```
- **Response:** `200 OK` (Rejects with 400 if session inactive or coordinates invalid)

### Stop Sharing Session
- **URL:** `POST /api/location/stop-sharing/`
- **Auth:** `IsTourist`
- **Response:** `200 OK`

---

## 4. SOS Distress Endpoints

### Create SOS Alert (Idempotent)
- **URL:** `POST /api/sos/create/`
- **Auth:** `IsTourist`
- **Payload:**
  ```json
  {
    "client_request_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "alert_message": "Immediate rescue needed",
    "category": "MEDICAL_EMERGENCY",
    "latitude": 12.9716000,
    "longitude": 77.5946000,
    "location_text": "Trail marker #4"
  }
  ```
- **Response:** `201 Created` (or `200 OK` if duplicate `client_request_id` or active SOS within 60s window)

### Cancel SOS Alert
- **URL:** `POST /api/sos/<id>/cancel/`
- **Auth:** `IsTourist` (Only while status is PENDING or ACKNOWLEDGED)
- **Payload:** `{"reason": "False alarm / Accidental press"}`
- **Response:** `200 OK`

---

## 5. Incidents Endpoints

### Create Incident
- **URL:** `POST /api/incidents/`
- **Auth:** `IsTourist`
- **Payload:**
  ```json
  {
    "incident_type": "THEFT",
    "title": "Stolen Luggage",
    "description": "Bag taken from bus terminal",
    "incident_datetime": "2026-11-30T09:30:00Z",
    "location_text": "Central Terminal Gate 3"
  }
  ```
- **Response:** `201 Created`

---

## 6. Admin Endpoints

- `GET /api/admin/incidents/`: Queue listing with filters
- `POST /api/admin/assign-team/`: Dispatch field unit (`incident_id`, `team_id`, `notes`)
- `PUT /api/admin/incident-status/`: State machine transition (`incident_id`, `status`, `note`)
- `GET /api/admin/active-locations/`: Authorized active targets only
- `GET /api/admin/analytics/`: Real database aggregations

---

## 7. Response Team Endpoints

- `GET /api/team/assignments/`: List of assigned incidents
- `GET /api/team/incidents/<id>/`: Data-minimized incident detail (Returns 404 if unassigned)
- `POST /api/team/assignments/<id>/accept/`: Accept assignment & mark RESPONDING
- `POST /api/team/update-status/`: Transition to RESPONDING or RESOLVED
- `POST /api/team/response-notes/`: Log field update note
