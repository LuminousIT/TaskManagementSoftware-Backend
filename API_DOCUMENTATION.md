# Task Management System - API Documentation

## Table of Contents
- [Overview](#overview)
- [Getting Started](#getting-started)
- [Authentication](#authentication)
- [API Endpoints](#api-endpoints)
- [Testing Guide](#testing-guide)
- [Error Handling](#error-handling)
- [Security](#security)

---

## Overview

This is a RESTful API for a Task Management System built with Flask. The API uses JWT-based authentication with access and refresh tokens.

**Base URL:** `http://localhost:5001/api/v1`

**Tech Stack:**
- Flask 3.1.2
- PostgreSQL (SQLAlchemy 2.0.25)
- JWT Authentication (PyJWT 2.9.0)
- Bcrypt Password Hashing

---

## Getting Started

### Prerequisites
- Python 3.13+
- PostgreSQL
- uv (package manager)

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd TaskManagementSoftware-Backend
```

2. **Install dependencies**
```bash
uv pip install -r requirements.txt
```

3. **Configure environment**
Create a `.env` file in the project root:
```bash
# Database
DATABASE_URL=postgresql://tms_user:tms_password@localhost:5432/tms_db
TEST_DATABASE_URL=postgresql://tms_user:tms_password@localhost:5432/tms_test

# JWT Configuration
JWT_SECRET_KEY=your-secret-key-here-min-256-bits
JWT_ACCESS_TOKEN_EXPIRES=900
JWT_REFRESH_TOKEN_EXPIRES=604800
JWT_REFRESH_TOKEN_EXPIRES_LONG=2592000

# Server Configuration
HOST=0.0.0.0
PORT=5001
DEBUG=True
ENV=development

# Security
BCRYPT_LOG_ROUNDS=12
LOGIN_MAX_ATTEMPTS=5
LOGIN_WINDOW_SECONDS=900
LOGIN_BLOCK_DURATION=900

# CORS
CORS_ORIGINS=http://localhost:3000
CORS_SUPPORTS_CREDENTIALS=True
```

4. **Start the server**
```bash
uv run python run.py
```

The database will initialize automatically on first run.

---

## Authentication

This API uses **JWT-based authentication** with two types of tokens:

### Token Types

| Token Type | Lifetime | Storage | Purpose |
|------------|----------|---------|---------|
| **Access Token** | 15 minutes | Client (memory/localStorage) | API authorization |
| **Refresh Token** | 7-30 days | HTTPOnly cookie | Issue new access tokens |

### Authentication Flow

```
1. Register/Login → Receive access token + refresh token (in cookie)
2. Use access token in Authorization header for API requests
3. When access token expires → Use refresh token to get new access token
4. Logout → Revoke refresh token
```

### Using Authentication

**Include access token in requests:**
```http
Authorization: Bearer <access_token>
```

**Refresh token is automatically included via HTTPOnly cookie**

---

## API Endpoints

### Health Check

#### GET /health
Check if the API is running.

**Request:**
```bash
curl http://localhost:5001/api/v1/health
```

**Response: 200 OK**
```json
{
  "status": "healthy"
}
```

---

### Authentication Endpoints

#### POST /auth/register
Create a new user account.

**Request:**
```bash
curl -X POST http://localhost:5001/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!",
    "name": "John Doe"
  }' \
  -c cookies.txt
```

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "name": "John Doe"
}
```

**Validation Rules:**
- `email`: Valid email format, max 255 characters
- `password`: 8-128 characters, must contain uppercase, lowercase, and number
- `name`: 2-100 characters

**Response: 201 Created**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "name": "John Doe",
    "createdAt": "2026-01-12T10:30:00Z"
  },
  "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": 900
}
```

**Cookie Set:**
```
Set-Cookie: refresh_token=<token>; Path=/api/v1/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=604800
```

**Error Responses:**
- `400 Bad Request`: Validation errors
- `409 Conflict`: Email already exists

---

#### POST /auth/login
Authenticate an existing user.

**Request:**
```bash
curl -X POST http://localhost:5001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!",
    "rememberMe": true
  }' \
  -c cookies.txt
```

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "rememberMe": false
}
```

**Parameters:**
- `rememberMe` (optional): If `true`, extends refresh token lifetime to 30 days (default: 7 days)

**Response: 200 OK**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "name": "John Doe",
    "createdAt": "2026-01-12T10:30:00Z"
  },
  "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": 900
}
```

**Error Responses:**
- `400 Bad Request`: Missing fields
- `401 Unauthorized`: Invalid credentials
- `429 Too Many Requests`: Rate limit exceeded (5 attempts per 15 minutes)

**Rate Limiting:**
After 5 failed login attempts within 15 minutes, the account is temporarily locked. The response includes a `Retry-After` header indicating when to retry.

---

#### GET /auth/me
Get current authenticated user information.

**Request:**
```bash
curl -X GET http://localhost:5001/api/v1/auth/me \
  -H "Authorization: Bearer <access_token>"
```

**Response: 200 OK**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "name": "John Doe",
    "createdAt": "2026-01-12T10:30:00Z",
    "updatedAt": "2026-01-12T10:30:00Z"
  }
}
```

**Error Responses:**
- `401 Unauthorized`: Missing or invalid access token
- `404 Not Found`: User not found

---

#### POST /auth/refresh
Get a new access token using refresh token.

**Request:**
```bash
curl -X POST http://localhost:5001/api/v1/auth/refresh \
  -b cookies.txt \
  -c cookies.txt
```

**Response: 200 OK**
```json
{
  "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": 900
}
```

**Cookie Updated:**
A new refresh token is issued (token rotation for security).

**Error Responses:**
- `401 Unauthorized`: Missing or invalid refresh token
- `403 Forbidden`: Token reuse detected (security breach)

**Security Note:**
If a previously-used refresh token is submitted again, the entire token family is revoked, and the user must log in again.

---

#### POST /auth/logout
Logout and invalidate refresh token.

**Request:**
```bash
curl -X POST http://localhost:5001/api/v1/auth/logout \
  -b cookies.txt
```

**Response: 200 OK**
```json
{
  "success": true,
  "message": "Logged out successfully"
}
```

**Cookie Cleared:**
```
Set-Cookie: refresh_token=; Path=/api/v1/auth; Max-Age=0
```

---

## Testing Guide

### Manual Testing with cURL

#### Complete Authentication Flow

**1. Register a new user**
```bash
curl -X POST http://localhost:5001/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "TestPass123!",
    "name": "Test User"
  }' \
  -c cookies.txt -v
```

**2. Save the access token**
Copy the `accessToken` from the response.

**3. Test protected endpoint**
```bash
curl -X GET http://localhost:5001/api/v1/auth/me \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN_HERE"
```

**4. Refresh the access token**
```bash
curl -X POST http://localhost:5001/api/v1/auth/refresh \
  -b cookies.txt -c cookies.txt -v
```

**5. Logout**
```bash
curl -X POST http://localhost:5001/api/v1/auth/logout \
  -b cookies.txt
```

---

### Testing Error Scenarios

#### Test validation errors (400)
```bash
# Invalid email
curl -X POST http://localhost:5001/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "invalid-email", "password": "Pass123!", "name": "Test"}'

# Weak password (missing uppercase)
curl -X POST http://localhost:5001/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "password123", "name": "Test"}'
```

#### Test rate limiting (429)
```bash
# Make 6 failed login attempts
for i in {1..6}; do
  curl -X POST http://localhost:5001/api/v1/auth/login \
    -H "Content-Type: application/json" \
    -d '{"email": "test@example.com", "password": "wrongpassword"}'
done
```

#### Test unauthorized access (401)
```bash
# Access protected route without token
curl -X GET http://localhost:5001/api/v1/auth/me
```

#### Test token reuse detection (403)
```bash
# 1. Refresh token once
curl -X POST http://localhost:5001/api/v1/auth/refresh \
  -b cookies.txt -c cookies_new.txt

# 2. Try to use the old cookie again
curl -X POST http://localhost:5001/api/v1/auth/refresh \
  -b cookies.txt
# Returns 403 TOKEN_REUSE_DETECTED
```

---

### Automated Testing with pytest

#### Setup test environment
```bash
# Run all tests
uv run pytest

# Run with coverage report
uv run pytest --cov=src --cov-report=html

# Run specific test file
uv run pytest tests/test_auth_endpoints.py

# Run with verbose output
uv run pytest -v
```

#### Create test fixtures (tests/conftest.py)
```python
import pytest
from src.app import create_app
from src.database import db
from src.models import User
from src.utils.password_utils import hash_password

@pytest.fixture
def app():
    app = create_app()
    app.config.from_object('src.config.TestingConfig')

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def test_user(app):
    user = User(
        email='test@example.com',
        password_hash=hash_password('password123'),
        name='Test User'
    )
    db.session.add(user)
    db.session.commit()
    return user
```

---

## Error Handling

All error responses follow a consistent format:

```json
{
  "error": "ERROR_CODE",
  "message": "Human readable error message",
  "timestamp": "2026-01-12T10:30:00Z"
}
```

### Common Error Codes

| Status Code | Error Code | Description |
|-------------|------------|-------------|
| 400 | `VALIDATION_ERROR` | Invalid input data |
| 400 | `INVALID_REQUEST` | Missing request body |
| 401 | `UNAUTHORIZED` | Missing or invalid authentication |
| 401 | `INVALID_CREDENTIALS` | Wrong email or password |
| 401 | `TOKEN_EXPIRED` | Access token has expired |
| 401 | `INVALID_TOKEN` | Malformed or invalid token |
| 403 | `TOKEN_REUSE_DETECTED` | Security breach - token reused |
| 404 | `NOT_FOUND` | Resource not found |
| 404 | `USER_NOT_FOUND` | User does not exist |
| 409 | `EMAIL_EXISTS` | Email already registered |
| 429 | `TOO_MANY_ATTEMPTS` | Rate limit exceeded |
| 500 | `INTERNAL_ERROR` | Server error |

### Validation Error Format

For validation errors (400), the response includes field-specific errors:

```json
{
  "error": "VALIDATION_ERROR",
  "message": "Invalid input data",
  "fields": {
    "email": ["Must be a valid email address"],
    "password": ["Must be at least 8 characters", "Must contain uppercase letter"]
  },
  "timestamp": "2026-01-12T10:30:00Z"
}
```

---

## Security

### Password Security
- **Hashing**: bcrypt with 12 rounds (configurable)
- **Requirements**:
  - 8-128 characters
  - At least one uppercase letter
  - At least one lowercase letter
  - At least one number

### Token Security
- **Algorithm**: HS256 (HMAC with SHA-256)
- **Access Token**: Short-lived (15 minutes), stored client-side
- **Refresh Token**: Long-lived (7-30 days), stored in HTTPOnly cookie
- **Token Rotation**: New refresh token issued on each refresh
- **Token Reuse Detection**: Entire token family revoked if reuse detected

### Cookie Security
- **HTTPOnly**: Prevents JavaScript access
- **Secure**: HTTPS only in production
- **SameSite**: Strict (prevents CSRF)
- **Path**: Scoped to `/api/v1/auth` only

### Rate Limiting
- **Login attempts**: 5 failures per 15 minutes per email
- **Block duration**: 15 minutes
- **Tracked by**: Email and IP address

### Additional Security Measures
- Generic error messages (no email enumeration)
- IP address and User-Agent logging for audit trail
- CORS configuration for allowed origins
- Password hash never returned in API responses

---

## Flask CLI Commands

Useful commands for database management:

```bash
# Initialize database tables
uv run flask --app src.app init-db

# Drop all tables
uv run flask --app src.app drop-db --yes

# Seed test user (test@example.com / password123)
uv run flask --app src.app seed-db

# Clean up expired tokens
uv run flask --app src.app cleanup-tokens

# Clean up old login attempts
uv run flask --app src.app cleanup-login-attempts
```

---

## Troubleshooting

### Issue: "Database connection error"
**Solution:**
1. Ensure PostgreSQL is running
2. Check `DATABASE_URL` in `.env` file
3. Verify database credentials
4. Create database if it doesn't exist

### Issue: "refresh_token cookie not found"
**Solution:**
1. Cookie path is `/api/v1/auth` - only sent to auth endpoints
2. Use `-b cookies.txt` flag in cURL to send cookies
3. Ensure cookies.txt file contains `refresh_token`

### Issue: "401 Unauthorized on /auth/me"
**Solution:**
1. Token format must be: `Bearer <token>` (note the space)
2. Token expires in 15 minutes - get a fresh one
3. Check Authorization header is set correctly

### Issue: "Rate limit exceeded"
**Solution:**
Wait 15 minutes or clean login_attempts table:
```bash
uv run flask --app src.app cleanup-login-attempts
```

---

## API Versioning

Current version: **v1**

All endpoints are prefixed with `/api/v1`. Future versions will use `/api/v2`, etc.


---

**Last Updated:** January 12, 2026
**API Version:** 1.0
**Author:** Samuel Olumide Oluwole
