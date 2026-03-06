# Multi-Tenant Organization Manager

A production-ready Django REST API implementing multi-tenancy with JWT authentication, role-based access control (RBAC), PostgreSQL full-text search, audit logging, and an AI-powered chatbot for activity analysis.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [API Endpoints](#api-endpoints)
- [Database Schema](#database-schema)
- [Design Tradeoffs](#design-tradeoffs)
- [Running Locally](#running-locally)
- [Running with Docker](#running-with-docker)
- [Running Tests](#running-tests)
- [Project Structure](#project-structure)
- [Environment Variables](#environment-variables)

---

## Overview

This system allows users to create organizations, invite members, manage items with role-based visibility, track all activity through audit logs, and query those logs using an AI chatbot with streaming support.

**Key capabilities:**

- JWT authentication (access + refresh tokens)
- Multi-tenant data isolation — users only see data within their organizations
- RBAC — Admins and Members have different permissions per endpoint
- PostgreSQL full-text search on organization members
- Append-only audit logs with composite indexing
- AI chatbot (OpenAI / Gemini) with Server-Sent Events streaming

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT (Browser / Postman)               │
└─────────────────────────┬───────────────────────────────────────┘
                          │  HTTP Requests + JWT Bearer Token
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Django REST Framework                        │
│                                                                 │
│   ┌──────────────┐  ┌──────────────┐  ┌─────────────────────┐  │
│   │ Authentication│  │Organizations │  │      Chatbot        │  │
│   │   /auth/*    │  │/organizations│  │  /audit-logs/ask    │  │
│   └──────┬───────┘  └──────┬───────┘  └──────────┬──────────┘  │
│          │                 │                       │             │
│   ┌──────▼─────────────────▼───────────────────────▼──────────┐ │
│   │              Permission Layer (RBAC)                       │ │
│   │   IsOrgAdmin  ──►  Admin-only endpoints                   │ │
│   │   IsOrgMember ──►  Admin + Member endpoints               │ │
│   └────────────────────────┬───────────────────────────────────┘ │
└────────────────────────────┼─────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      PostgreSQL Database                         │
│                                                                 │
│   users ──────────────► memberships ◄──────── organizations    │
│                              │                                  │
│                         (role: admin                            │
│                          or member)                             │
│                                                                 │
│   items ──────────────► organization                           │
│   audit_logs ─────────► organization                           │
│                                                                 │
│   GIN Index on memberships.search_vector (full-text search)    │
│   Composite Index on audit_logs(organization, created_at)      │
└─────────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      AI Provider (Optional)                      │
│                                                                 │
│   OpenAI GPT  ──► Streaming tokens via SSE                     │
│   Google Gemini ──► Streaming tokens via SSE                   │
└─────────────────────────────────────────────────────────────────┘
```

### App Structure

The project is split into focused Django apps, each owning its domain:

```
apps/
├── authentication/    # Custom User model, register, login, JWT
├── organizations/     # Orgs, memberships, RBAC permissions, FTS
├── items/             # Items with flexible JSON schema
├── audit_logs/        # Append-only activity log
└── chatbot/           # AI chatbot with streaming responses
```

### Request Lifecycle

```
Request arrives
      │
      ▼
JWT Middleware — validates Bearer token, sets request.user
      │
      ▼
Permission Class — IsOrgAdmin or IsOrgMember
  checks Membership table for user+org combination
      │
      ├── Not authenticated ──► 401 Unauthorized
      ├── Not a member      ──► 403 Forbidden
      ├── Wrong role        ──► 403 Forbidden
      │
      ▼
View executes business logic
      │
      ▼
AuditLog entry written (on mutations)
      │
      ▼
JSON Response returned
```

---

## API Endpoints

### Authentication

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| POST | `/auth/register` | Public | Register new user, returns JWT tokens |
| POST | `/auth/login` | Public | Login, returns JWT tokens |
| POST | `/auth/refresh` | Public | Refresh access token |

### Organizations

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| POST | `/organizations/` | Any authenticated user | Create organization (creator becomes Admin) |
| POST | `/organizations/{id}/user` | Admin only | Invite existing user to org |
| GET | `/organizations/{id}/users` | Admin only | List all members (paginated) |
| GET | `/organizations/{id}/users/search?q=` | Admin only | Full-text search members |
| POST | `/organizations/{id}/item` | Admin + Member | Create item with flexible JSON details |
| GET | `/organizations/{id}/items` | Admin + Member | Admin sees all; Member sees own only |
| GET | `/organizations/{id}/audit-logs` | Admin only | Paginated activity log |
| POST | `/organizations/{id}/audit-logs/ask` | Admin only | AI chatbot with streaming SSE |

### Request / Response Examples

**Register**
```json
POST /auth/register
{
  "email": "user@example.com",
  "password": "SecurePass123",
  "full_name": "John Doe"
}

Response 201:
{
  "message": "Account created successfully.",
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer"
}
```

**Create Organization**
```json
POST /organizations/
Authorization: Bearer <token>
{ "org_name": "Acme Corp" }

Response 201:
{ "org_id": 1 }
```

**Create Item**
```json
POST /organizations/1/item
Authorization: Bearer <token>
{
  "item_details": {
    "title": "Laptop",
    "price": 999,
    "color": "silver",
    "warranty_years": 2
  }
}

Response 201:
{ "item_id": 7 }
```

**AI Chatbot (Streaming)**
```json
POST /organizations/1/audit-logs/ask
Authorization: Bearer <token>
{ "message": "What happened in this org today?" }

Response: Server-Sent Events stream
data: {"token": "Today"}
data: {"token": " there"}
data: {"token": " were"}
data: {"token": " 3 items created..."}
data: {"done": true}
```

---

## Database Schema

```sql
-- Custom user model (email login, no username)
users (
  id            BIGSERIAL PRIMARY KEY,
  email         VARCHAR UNIQUE NOT NULL,
  full_name     VARCHAR NOT NULL,
  password      VARCHAR NOT NULL,         -- PBKDF2 hashed
  is_active     BOOLEAN DEFAULT TRUE,
  is_staff      BOOLEAN DEFAULT FALSE,
  created_at    TIMESTAMP
)

-- Organizations
organizations (
  id            BIGSERIAL PRIMARY KEY,
  name          VARCHAR NOT NULL,
  created_by    FK → users,
  created_at    TIMESTAMP
)

-- Join table: user ↔ organization with role
memberships (
  id             BIGSERIAL PRIMARY KEY,
  user_id        FK → users,
  organization_id FK → organizations,
  role           VARCHAR CHECK IN ('admin', 'member'),
  joined_at      TIMESTAMP,
  search_vector  TSVECTOR,               -- pre-computed for FTS
  UNIQUE (user_id, organization_id)
)
-- GIN index for O(log n) full-text search
CREATE INDEX ON memberships USING GIN(search_vector);

-- Items with flexible JSONB schema
items (
  id             BIGSERIAL PRIMARY KEY,
  organization_id FK → organizations,
  created_by     FK → users,
  details        JSONB NOT NULL,          -- arbitrary key-value pairs
  created_at     TIMESTAMP
)

-- Append-only audit log
audit_logs (
  id             BIGSERIAL PRIMARY KEY,
  organization_id FK → organizations,
  actor_id       FK → users ON DELETE SET NULL,  -- preserved if user deleted
  action         VARCHAR NOT NULL,
  details        JSONB DEFAULT {},
  created_at     TIMESTAMP
)
-- Composite index for "today's logs" queries (used by chatbot)
CREATE INDEX ON audit_logs (organization_id, created_at);
```

---

## Design Tradeoffs

### 1. Django vs FastAPI

| | Django | FastAPI |
|--|--------|---------|
| ORM | Mature, battle-tested | SQLAlchemy (more setup) |
| Auth | Built-in + simplejwt | Manual setup |
| Admin panel | Built-in | Not included |
| Async | Limited (sync by default) | Native async |
| Speed | Slightly slower | Faster for pure async |

**Decision:** Django was chosen for its mature ecosystem, built-in admin, and faster development velocity. The tradeoff is that Django is synchronous by default — for high-throughput async workloads, FastAPI would be preferable.

### 2. Membership Table as Join Table

Rather than storing role on the User or Organization model, role is stored on the `Membership` join table. This means:

- A user can be Admin in one org and Member in another simultaneously
- Removing a membership cleanly removes all role data
- The tradeoff is an extra JOIN on every permission check

### 3. JSONField for Item Details

The task specifies "arbitrary key-value pairs" for item details. PostgreSQL's `JSONB` was chosen over a fixed schema because:

- No migrations needed when new item fields are added
- JSONB is indexed and queryable (unlike plain JSON)
- The tradeoff is loss of type safety and harder validation

### 4. Append-Only Audit Logs

Audit logs are never updated or deleted. The `actor` FK uses `SET NULL` so logs survive if a user is deleted. The composite index on `(organization_id, created_at)` optimizes the most common query pattern (today's logs for an org). The tradeoff is unbounded table growth over time — a production system would need an archival strategy.

### 5. Pre-computed Search Vector

The `search_vector` tsvector column on `Membership` is pre-computed and stored rather than computed at query time. This means:

- Search queries are O(log n) via the GIN index instead of O(n) table scans
- The tradeoff is the vector must be updated every time a user's name or email changes

### 6. JWT Token Lifetime

| Token | Lifetime | Reason |
|-------|----------|--------|
| Access token | 24 hours | Balance between security and UX |
| Refresh token | 7 days | Allows week-long sessions without re-login |

For higher security environments, access tokens should be shortened to 15–60 minutes with a silent refresh mechanism.

### 7. AI Streaming with Server-Sent Events

The chatbot uses `StreamingHttpResponse` with SSE format (`data: {json}\n\n`) rather than WebSockets because:

- SSE is unidirectional (server → client) which matches the use case
- No extra infrastructure needed (WebSockets require ASGI server)
- The tradeoff is SSE cannot receive messages after the stream starts — a new request is needed per message

The `X-Accel-Buffering: no` header is required to disable nginx buffering so tokens reach the client immediately.

---

## Running Locally

### Prerequisites

- Python 3.10+
- PostgreSQL 14+ installed and running locally
- Git

### Step 1 — Clone and set up virtual environment

```bash
git clone <your-repo-url>
cd multitenant

python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### Step 2 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 3 — Create the database

```bash
psql -U postgres -c "CREATE DATABASE multitenant_db;"
```

### Step 4 — Configure environment variables

Create a `.env` file in the project root:

```env
# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=*

# PostgreSQL (local)
POSTGRES_DB=multitenant_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_postgres_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# AI Chatbot (optional — leave blank to disable)
AI_PROVIDER=openai
OPENAI_API_KEY=
GEMINI_API_KEY=
```

Generate a secret key:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### Step 5 — Run migrations

```bash
python manage.py makemigrations authentication
python manage.py makemigrations organizations
python manage.py makemigrations items
python manage.py makemigrations audit_logs
python manage.py migrate
```

### Step 6 — Start the server

```bash
python manage.py runserver
```

API is now available at: `http://127.0.0.1:8000`

---

## Running with Docker

### Prerequisites

- Docker Desktop installed and running

### Start everything

```bash
docker compose up --build
```

This starts:
- PostgreSQL on port 5432
- Django on port 8000

### Start only the database (run Django locally)

```bash
docker compose up db -d
```

Then update `.env`:
```env
POSTGRES_HOST=localhost
```

And run Django locally:
```bash
python manage.py runserver
```

> **Note:** When running Django inside Docker, use `POSTGRES_HOST=db`. When running Django locally against a Docker database, use `POSTGRES_HOST=localhost`.

---

## Running Tests

### Prerequisites

- PostgreSQL running locally (or `docker compose up db -d`)
- Virtual environment activated

### Run all tests

```bash
pytest tests/ -v
```

### Run a specific test class

```bash
pytest tests/ -v -k TestAuthentication
pytest tests/ -v -k TestItems
pytest tests/ -v -k TestRBAC
```

### Run a single test

```bash
pytest tests/ -v -k test_member_sees_only_own_items
```

### What the tests cover

| Class | Tests | What it validates |
|-------|-------|-------------------|
| `TestAuthentication` | 8 | Register, login, JWT, unauthenticated access |
| `TestOrganizations` | 11 | Create org, invite users, list members, RBAC |
| `TestItems` | 6 | Create items, role-based visibility, org isolation |
| `TestAuditLogs` | 4 | View logs, audit trail creation |
| `TestRBAC` | 4 | Full role matrix: unauth / admin / member / outsider |

pytest-django automatically creates a temporary test database (`test_multitenant_db`) and destroys it after the run — your real data is never touched.

---

## Project Structure

```
multitenant/
├── config/
│   ├── settings.py          # All settings, reads from .env
│   ├── urls.py              # Root URL router
│   └── wsgi.py
│
├── apps/
│   ├── authentication/
│   │   ├── models.py        # Custom User (email login)
│   │   ├── serializers.py   # RegisterSerializer, LoginSerializer
│   │   ├── views.py         # RegisterView, LoginView
│   │   └── urls.py
│   │
│   ├── organizations/
│   │   ├── models.py        # Organization, Membership (+ search_vector)
│   │   ├── serializers.py   # Org, Invite, Member serializers
│   │   ├── views.py         # All org + item + audit-log views
│   │   ├── permissions.py   # IsOrgAdmin, IsOrgMember
│   │   └── urls.py
│   │
│   ├── items/
│   │   ├── models.py        # Item (JSONB details)
│   │   └── serializers.py
│   │
│   ├── audit_logs/
│   │   ├── models.py        # AuditLog (append-only)
│   │   └── serializers.py
│   │
│   └── chatbot/
│       └── views.py         # ChatbotView (SSE streaming)
│
├── tests/
│   ├── conftest.py          # DB setup for pytest
│   └── test_main.py         # 33 automated tests
│
├── .env                     # Secrets (never commit this)
├── .gitignore
├── requirements.txt
├── pytest.ini
├── Dockerfile
├── docker-compose.yml
└── manage.py
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | Yes | Django secret key |
| `DEBUG` | No | `True` for development, `False` for production |
| `ALLOWED_HOSTS` | No | Comma-separated allowed hosts, use `*` for dev |
| `POSTGRES_DB` | Yes | Database name |
| `POSTGRES_USER` | Yes | Database user |
| `POSTGRES_PASSWORD` | Yes | Database password |
| `POSTGRES_HOST` | Yes | `localhost` for local, `db` for Docker |
| `POSTGRES_PORT` | No | Default: `5432` |
| `AI_PROVIDER` | No | `openai` or `gemini` |
| `OPENAI_API_KEY` | No | Required if `AI_PROVIDER=openai` |
| `GEMINI_API_KEY` | No | Required if `AI_PROVIDER=gemini` |

> ⚠️ Never commit `.env` to version control. It is excluded via `.gitignore`.
