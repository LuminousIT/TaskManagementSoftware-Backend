# Codebase Architecture Overview

## Project Structure

```
TaskManagementSoftware-Backend/
├── run.py                    # Application entry point
├── requirements.txt          # Python dependencies
├── migrations/               # Alembic database migrations
├── documentation/            # API documentation
└── src/                      # Main application
    ├── app.py                # Flask app factory
    ├── config.py             # Environment configurations
    ├── database.py           # SQLAlchemy setup
    ├── models/               # ORM models
    ├── services/             # Business logic layer
    ├── utils/                # Helpers & validators
    └── api/
        ├── middleware/       # Auth & error handlers
        └── v1/routes/        # API endpoints
```

---

## Layered Architecture

The codebase follows a **3-tier architecture**:

```
┌─────────────────────────────────────────────┐
│           API Layer (Routes)                │  ← HTTP handling
│  health.py, auth.py, tasks.py, tags.py,    │
│  sync.py                                    │
├─────────────────────────────────────────────┤
│         Service Layer (Business Logic)      │  ← Domain logic
│  AuthService, TaskService, TagService,     │
│  SyncService                               │
├─────────────────────────────────────────────┤
│           Data Layer (Models)               │  ← Database access
│  User, Task, Tag, TaskTag, RefreshToken,   │
│  LoginAttempt, SyncOperation               │
└─────────────────────────────────────────────┘
```

**Rationale**: Separation of concerns enables:
- Independent testing of each layer
- Easy refactoring without cascading changes
- Clear code organization and maintainability

---

## Key Architectural Patterns

### 1. Service Layer Pattern

Each domain has a dedicated service class with static methods:

| Service | Purpose |
|---------|---------|
| `AuthService` | Registration, login, token management, rate limiting |
| `TaskService` | Task CRUD, filtering, pagination, soft delete |
| `TagService` | Tag CRUD, ownership verification |
| `SyncService` | Offline-first sync, conflict resolution, idempotency |

**Rationale**: Centralizes business logic, makes routes thin handlers that delegate to services.

### 2. Custom Exception Hierarchy

Each service defines specific exceptions:

```
TaskServiceError (base)
├── TaskNotFoundError
├── TaskForbiddenError
├── TaskConflictError
└── TaskValidationError
```

**Rationale**: Enables precise error handling in routes and consistent error responses.

### 3. Optimistic Locking

Tasks and Tags have a `version` field incremented on every update:

```python
# Update requires matching version
if task.version != provided_version:
    raise TaskConflictError(...)  # 409 Conflict
task.increment_version()
```

**Rationale**: Prevents lost updates in concurrent editing scenarios without pessimistic locks.

### 4. Soft Delete Pattern

Entities have `is_deleted` and `deleted_at` fields instead of hard deletion:

```python
def soft_delete(self):
    self.is_deleted = True
    self.deleted_at = datetime.utcnow()
    self.increment_version()
```

**Rationale**:
- Maintains audit trail
- Enables sync clients to know about deletions
- Allows restoration of accidentally deleted items

### 5. Token Family Tracking

Refresh tokens belong to a "family" (session):

```
Token A (family: xyz) → used → issues Token B (family: xyz)
                                └→ Token A marked as "used"

If Token A is used again → entire family (xyz) is revoked
```

**Rationale**: Detects token theft/reuse attacks and revokes all session tokens.

### 6. Idempotency for Sync

`SyncOperation` model tracks processed operations:

```python
# Check if operation already processed
existing = SyncOperation.query.filter_by(
    user_id=user_id,
    operation_id=client_operation_id
).first()

if existing:
    return json.loads(existing.result)  # Replay cached result
```

**Rationale**: Essential for offline-first apps where clients may retry requests.

---

## Database Schema

### Entity Relationship Diagram

```
┌──────────┐       ┌──────────┐       ┌──────────┐
│   User   │──────<│   Task   │>──────│   Tag    │
└──────────┘ 1:N   └──────────┘ M:N   └──────────┘
     │                   │                  │
     │                   └──────────────────┘
     │                      TaskTag (join)
     │
     ├──< RefreshToken (1:N)
     │
     └──< LoginAttempt (tracks by email)
```

### Sync-Ready Fields

Both Task and Tag models include:

| Field | Purpose |
|-------|---------|
| `version` | Optimistic locking counter |
| `client_id` | Device identifier (excludes own changes on pull) |
| `last_synced_at` | Sync tracking |
| `is_deleted` | Soft delete flag |
| `deleted_at` | When deleted |

---

## Authentication Flow

```
                    ┌─────────────┐
                    │   Client    │
                    └──────┬──────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    POST /login     POST /refresh    Protected Route
           │               │               │
           ▼               ▼               ▼
    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
    │ AuthService  │ │ JWT Utils    │ │ @token_req   │
    │ .login()     │ │ .decode()    │ │ decorator    │
    └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
           │               │               │
           ▼               ▼               ▼
    ┌──────────────────────────────────────────────┐
    │                  Database                     │
    │  RefreshToken, LoginAttempt (rate limiting)  │
    └──────────────────────────────────────────────┘
```

**Key Features**:
- JWT access tokens (short-lived, 15 minutes)
- HTTP-only cookie refresh tokens (long-lived, 7-30 days)
- Token rotation on refresh
- Rate limiting by email + IP
- Remember-me extends refresh token lifetime

---

## Sync Architecture

The sync system implements a **3-phase sync protocol**:

```
Phase 1: PUSH          Phase 2: RESOLVE        Phase 3: PULL
──────────────         ──────────────          ──────────────
Client → Server        Client ↔ Server         Server → Client

Upload local          Handle conflicts         Download remote
changes               (use-local/remote/       changes since
                      merge)                   last sync
```

**Key Design Decisions**:

| Decision | Rationale |
|----------|-----------|
| Client exclusion on pull | Don't echo back own changes |
| Operation ID idempotency | Safe retries for unreliable networks |
| Version-based conflicts | Simple but effective conflict detection |
| Temp ID mapping | Client creates offline, gets server ID after sync |
| Max 100 operations/batch | Prevents payload overflow |

---

## Validation Strategy

3-tier validation ensures data integrity:

```
Layer 1: Utils (validators.py)
  └─ Email format, password strength, UUID format, etc.

Layer 2: Service
  └─ Business rules, ownership checks, relationship validation

Layer 3: Database
  └─ CHECK constraints, UNIQUE constraints, FK constraints
```

**Rationale**: Defense in depth - even if one layer fails, others catch invalid data.

---

## Configuration Management

Environment-specific configs in `src/config.py`:

| Config | Purpose |
|--------|---------|
| `DevelopmentConfig` | Debug mode, SQL echo, relaxed settings |
| `TestingConfig` | Fast bcrypt (4 rounds), disabled rate limiting |
| `ProductionConfig` | Enforced validations, separate secrets required |

**Key Settings**:
- JWT expiration times (access: 900s/15min, refresh: 7/30 days)
- Bcrypt rounds (12 for prod, 4 for tests)
- Rate limiting (5 attempts per 15 minutes)
- PostgreSQL connection pooling

---

## Route Organization

All routes versioned under `/api/v1`:

```
/api/v1/
├── health          GET         → Health check
├── dashboard       GET         → Task summary stats
├── auth/
│   ├── register    POST        → Create account
│   ├── login       POST        → Get tokens
│   ├── logout      POST        → Revoke token
│   ├── refresh     POST        → Rotate tokens
│   └── me          GET         → Get current user
├── tasks/
│   ├── /           GET, POST   → List/Create
│   ├── /<id>       GET, PUT, PATCH, DELETE
│   └── /bulk       POST        → Bulk operations
├── tags/
│   ├── /           GET, POST   → List/Create
│   └── /<id>       GET, PUT, PATCH, DELETE
└── sync/
    ├── push        POST        → Upload changes
    ├── pull        POST        → Download changes
    ├── status      GET         → Check pending
    ├── resolve     POST        → Resolve conflicts
    └── full        POST        → Combined push+pull
```

---

## Models Summary

| Model | Purpose | Key Features |
|-------|---------|--------------|
| `User` | User accounts | Email/password auth, relationships to tasks/tags |
| `Task` | Task items | Soft delete, versioning, tags M:N, sync fields |
| `Tag` | Task labels | Color, soft delete, versioning, sync fields |
| `TaskTag` | Join table | Task-Tag M:N relationship |
| `RefreshToken` | JWT tracking | Family tracking, revocation, usage tracking |
| `LoginAttempt` | Rate limiting | Email + IP based tracking |
| `SyncOperation` | Idempotency | Operation caching for replay |

---

## Services Summary

| Service | Methods | Purpose |
|---------|---------|---------|
| `AuthService` | register, login, logout, logout_all, refresh | Authentication & token management |
| `TaskService` | get_tasks, create, update, delete, restore | Task CRUD with filtering |
| `TagService` | get_tags, create, update, delete | Tag management |
| `SyncService` | push, pull, status, resolve, full | Offline-first sync |
| `DashboardService` | get_summary | Aggregated task statistics |

---

## Why These Choices?

| Choice | Why |
|--------|-----|
| **Flask** | Lightweight, flexible, extensive ecosystem |
| **SQLAlchemy 2.0** | Modern ORM with excellent type support |
| **PostgreSQL only** | ACID compliance, JSON support, mature |
| **Static service methods** | Simple, no instance state needed |
| **Soft deletes** | Audit trail + sync compatibility |
| **Version field** | Simple optimistic locking |
| **Token families** | Security against token reuse attacks |
| **Sync in SyncService** | Keeps sync logic isolated from CRUD |

---

## Key Files Reference

| File | Purpose |
|------|---------|
| `run.py` | Application entry point |
| `src/app.py` | Flask app factory with blueprint registration |
| `src/config.py` | Environment configurations |
| `src/database.py` | SQLAlchemy initialization |
| `src/models/*.py` | ORM model definitions |
| `src/services/*.py` | Business logic layer |
| `src/utils/validators.py` | Input validation functions |
| `src/utils/jwt_utils.py` | JWT token utilities |
| `src/utils/responses.py` | Standardized response formatters |
| `src/api/middleware/auth.py` | @token_required decorator |
| `src/api/middleware/error_handlers.py` | Global error handling |
| `src/api/v1/routes/*.py` | API endpoint implementations |

---

## Tech Stack

| Category | Technology | Version |
|----------|------------|---------|
| Framework | Flask | 3.1.2 |
| ORM | SQLAlchemy | 2.0.45 |
| Database | PostgreSQL | - |
| Auth | PyJWT | 2.9.0 |
| Password | bcrypt | 4.2.1 |
| Migrations | Flask-Migrate | 4.0.5 |
| CORS | Flask-CORS | 6.0.2 |
| Validation | marshmallow | 3.23.2 |

---

This architecture is designed for a **production-ready, offline-first task management system** with strong security, data consistency, and scalability considerations.
