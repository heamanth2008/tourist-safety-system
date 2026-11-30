# System Quality Assurance & Test Plan

**Project:** Small Tourist Safety Monitoring and Incident Response System  
**Test Harness:** Django `TestCase` & Django REST Framework `APITestCase`  
**Execution Environment:** Python 3.13, Windows 10/11, Django 6.1 / 5.x

---

## 1. Equivalence Partitioning & Boundary Value Analysis

### Geolocation Coordinates
| Field | Valid Partition | Invalid Partitions | Boundary Values Tested |
| :--- | :--- | :--- | :--- |
| Latitude | `[-90.0000000, 90.0000000]` | `< -90.0`, `> 90.0`, non-numeric | `-90.0`, `0.0`, `90.0`, `95.0 (FAIL)` |
| Longitude | `[-180.0000000, 180.0000000]` | `< -180.0`, `> 180.0`, non-numeric | `-180.0`, `0.0`, `180.0`, `185.0 (FAIL)` |
| Accuracy | `[0.0, ∞)` | `< 0.0` | `0.0 (PASS)`, `-5.0 (FAIL)` |
| Timestamp | `(∞, now + 5 min]` | `> now + 5 min` (future timestamps) | `now + 10 min (FAIL)` |

### File Uploads
| File Purpose | Valid Size / MIME | Invalid Partitions | Boundary Tested |
| :--- | :--- | :--- | :--- |
| Profile Photo | `<= 2 MB`, JPEG/PNG | `> 2 MB`, PDF, EXE, SVG | `2 MB (PASS)`, `2.1 MB (FAIL)` |
| Incident Attachment | `<= 5 MB`, JPG/PNG/PDF | `> 5 MB`, EXE, ZIP | `5 MB (PASS)`, `5.1 MB (FAIL)` |

### Authentication & Passwords
| Parameter | Rule | Boundary Tested | Result |
| :--- | :--- | :--- | :--- |
| Password length | Min 8 chars | 7 chars (FAIL), 8 chars (PASS) | PASS |
| Confirm password | Exact match | Mismatched string (FAIL) | PASS |
| Lockout attempts | Max 5 failed attempts | 5th failure -> locked out for 15 min | PASS |

---

## 2. Decision Table: Status Lifecycle & Team Assignment

| Initial State | Requested Action | Actor | Allowed? | Resulting Incident State | Resulting Team State |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `PENDING` | Cancel | Tourist | YES | `CANCELLED` | — |
| `PENDING` | Cancel | Admin | NO | Rejected (Tourist only) | — |
| `RESPONDING` | Cancel | Tourist | NO | Rejected (Cannot cancel active response) | — |
| `PENDING` | Dispatch Team | Admin | YES | `ASSIGNED` | `BUSY` |
| `ASSIGNED` | Accept | Response Team | YES | `RESPONDING` | `BUSY` |
| `ASSIGNED` | Decline | Response Team | YES | `ASSIGNED` | `AVAILABLE` (Re-queue) |
| `RESPONDING` | Resolve | Response Team | YES | `RESOLVED` | `AVAILABLE` |
| `RESOLVED` | Close | Admin | YES | `CLOSED` | — |

---

## 3. Automated Test Suite Results Log

| Test Suite Module | Tests Executed | Assertion Focus | Actual Result |
| :--- | :---: | :--- | :---: |
| `accounts.tests` | 10 | Custom User, Email Auth, Lockout (5 attempts), Role Redirect, Role Access Block | **10 / 10 PASS** |
| `tourists.tests` | 3 | Profile updates, Emergency Contacts CRUD, Single Primary Contact Enforcement | **3 / 3 PASS** |
| `locations.tests` | 3 | Consented session tracking, Out-of-bounds rejection, 30-Day Purge command | **3 / 3 PASS** |
| `emergency.tests` | 3 | Atomic SOS generation, Idempotency key (UUID duplicate check), Tourist Cancel | **3 / 3 PASS** |
| `incidents.tests` | 2 | Incident submission, Tourist data isolation, Edit-only-while-PENDING gate | **2 / 2 PASS** |
| `notifications.tests` | 1 | Unread badge counts, mark single read, mark all read API | **1 / 1 PASS** |
| `core.tests` | 4 | Admin queue triage, Team dispatch, Toggle user activation, Live Location Privacy | **4 / 4 PASS** |
| `teams.tests` | 4 | Assigned incident view, Unassigned 404 gate, Accept dispatch, Data-minimization | **4 / 4 PASS** |
| `analytics.tests` | 3 | Exact database counts matching, Average acknowledgement calculation, CSV export | **3 / 3 PASS** |
| **TOTAL** | **33** | **End-to-End System Integration** | **100% PASS** |
