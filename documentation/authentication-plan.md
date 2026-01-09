# Authentication System Plan

## Table of Contents
- [Overview](#overview)
- [Authentication Architecture](#authentication-architecture)
- [Authentication Flow](#authentication-flow)
- [API Endpoints](#api-endpoints)
  - [POST /auth/register](#1-post-authregister)
  - [POST /auth/login](#2-post-authlogin)
  - [POST /auth/logout](#3-post-authlogout)
  - [GET /auth/me](#4-get-authme)
  - [POST /auth/refresh](#5-post-authrefresh)
- [Token Structure](#token-structure)
- [Database Schema](#database-schema)
- [Security Measures](#security-measures)
- [Environment Variables](#environment-variables)
- [Client-Side Implementation](#client-side-implementation-plan)
- [Testing Scenarios](#testing-scenarios)

---

## Overview

This document outlines the authentication system for the Task Manager application. The system uses JWT-based authentication with access and refresh tokens for secure, stateless authentication.

### Key Features
- JWT-based authentication (Access + Refresh tokens)
- HttpOnly cookies for refresh tokens (enhanced security)
- Authorization header for access tokens
- Stateless authentication (no session storage on server)
- Token rotation to prevent replay attacks
- Rate limiting to prevent brute force attacks

---

## Authentication Architecture

### Strategy
- **Access Token**: Short-lived (15 minutes), stored in memory/localStorage
- **Refresh Token**: Long-lived (7-30 days), stored in HttpOnly cookie
- **Token Rotation**: New refresh token issued on each refresh request
- **Optimistic Locking**: Version-based conflict detection

### Security Principles
1. **Defense in Depth**: Multiple layers of security
2. **Least Privilege**: Minimal token lifetime
3. **Token Rotation**: Prevent token replay attacks
4. **Rate Limiting**: Prevent brute force attempts
5. **Secure Storage**: HttpOnly cookies for sensitive tokens

---

## Authentication Flow

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│   Client    │         │   Server    │         │  Database   │
└──────┬──────┘         └──────┬──────┘         └──────┬──────┘
       │                       │                       │
       │  POST /auth/register  │                       │
       ├──────────────────────>│                       │
       │  {email, password}    │                       │
       │                       │  Hash password        │
       │                       │  Create user          │
       │                       ├──────────────────────>│
       │                       │                       │
       │                       │<──────────────────────┤
       │                       │  User created         │
       │                       │                       │
       │                       │  Generate tokens      │
       │                       │  - Access Token (15m) │
       │                       │  - Refresh Token (7d) │
       │                       │                       │
       │<──────────────────────┤                       │
       │  Set-Cookie: refresh  │                       │
       │  Body: {access, user} │                       │
       │                       │                       │
       │  Store access token   │                       │
       │  in memory/localStorage                       │
       │                       │                       │
       │  Subsequent requests  │                       │
       ├──────────────────────>│                       │
       │  Authorization: Bearer│                       │
       │                       │                       │
       │  Access token expires │                       │
       │  POST /auth/refresh   │                       │
       ├──────────────────────>│                       │
       │  Cookie: refresh      │  Verify refresh token │
       │                       │                       │
       │<──────────────────────┤                       │
       │  New access token     │                       │
```

---

## API Endpoints

### Base URL: `/api/v1`

---

## 1. POST /auth/register

### Purpose
Create a new user account and issue authentication tokens.

### Request

**Endpoint:** `POST /api/v1/auth/register`

**Headers:**
```http
Content-Type: application/json
```

**Body:**
```typescript
interface RegisterRequest {
  email: string;      // Valid email format
  password: string;   // Min 8 chars, 1 uppercase, 1 lowercase, 1 number
  name: string;       // Min 2 chars, max 100 chars
}
```

**Example:**
```json
{
  "email": "sam@example.com",
  "password": "SecurePass123!",
  "name": "Sam"
}
```

### Response

**Success (201 Created):**
```typescript
interface RegisterResponse {
  user: {
    id: string;
    email: string;
    name: string;
    createdAt: string;
  };
  accessToken: string;   // JWT, expires in 15 minutes
  expiresIn: number;     // Seconds until expiration (900)
}
```

**Response Headers:**
```http
Set-Cookie: refreshToken=<token>; HttpOnly; Secure; SameSite=Strict; Max-Age=604800
```

**Example Response:**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "sam@example.com",
    "name": "Sam",
    "createdAt": "2026-01-06T10:30:00Z"
  },
  "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": 900
}
```

### Error Responses

**400 Bad Request - Validation Error:**
```typescript
interface ValidationError {
  error: 'VALIDATION_ERROR';
  message: string;
  fields: {
    [key: string]: string[];  // Field name -> array of error messages
  };
}
```

**Example:**
```json
{
  "error": "VALIDATION_ERROR",
  "message": "Invalid input data",
  "fields": {
    "email": ["Must be a valid email address"],
    "password": ["Must be at least 8 characters", "Must contain uppercase letter"]
  }
}
```

**409 Conflict - User Already Exists:**
```json
{
  "error": "USER_EXISTS",
  "message": "An account with this email already exists"
}
```

### Validation Rules

```typescript
const registerValidation = {
  email: {
    required: true,
    format: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
    maxLength: 255,
    normalize: (email) => email.toLowerCase().trim()
  },
  password: {
    required: true,
    minLength: 8,
    maxLength: 128,
    pattern: /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/,
    message: 'Password must contain at least one uppercase letter, one lowercase letter, and one number'
  },
  name: {
    required: true,
    minLength: 2,
    maxLength: 100,
    trim: true
  }
};
```

### Backend Implementation Steps

1. **Validate input** (email format, password strength, name length)
2. **Check if user exists** (query by email)
3. **Hash password** using bcrypt (cost factor: 12)
4. **Create user record** in database
5. **Generate client ID** for sync purposes
6. **Generate access token** (JWT, 15 min expiration)
7. **Generate refresh token** (JWT, 7 day expiration)
8. **Store refresh token** in database (for revocation capability)
9. **Set HttpOnly cookie** with refresh token
10. **Return user data + access token**

---

## 2. POST /auth/login

### Purpose
Authenticate existing user and issue authentication tokens.

### Request

**Endpoint:** `POST /api/v1/auth/login`

**Headers:**
```http
Content-Type: application/json
```

**Body:**
```typescript
interface LoginRequest {
  email: string;
  password: string;
  rememberMe?: boolean;  // Optional: extends refresh token lifetime
}
```

**Example:**
```json
{
  "email": "sam@example.com",
  "password": "SecurePass123!",
  "rememberMe": true
}
```

### Response

**Success (200 OK):**
```typescript
interface LoginResponse {
  user: {
    id: string;
    email: string;
    name: string;
    createdAt: string;
  };
  accessToken: string;
  expiresIn: number;
}
```

**Response Headers:**
```http
Set-Cookie: refreshToken=<token>; HttpOnly; Secure; SameSite=Strict; Max-Age=<duration>
```

**Cookie Duration:**
- If `rememberMe: true` → Max-Age=2592000 (30 days)
- If `rememberMe: false` → Max-Age=604800 (7 days)

### Error Responses

**400 Bad Request:**
```json
{
  "error": "VALIDATION_ERROR",
  "message": "Email and password are required"
}
```

**401 Unauthorized:**
```json
{
  "error": "INVALID_CREDENTIALS",
  "message": "Invalid email or password"
}
```

> **Security Note:** Use same error message for both wrong email and wrong password to prevent email enumeration attacks.

**429 Too Many Requests:**
```json
{
  "error": "TOO_MANY_ATTEMPTS",
  "message": "Too many login attempts. Please try again in 15 minutes",
  "retryAfter": 900
}
```

### Rate Limiting Configuration

```typescript
const loginRateLimit = {
  perEmail: {
    maxAttempts: 5,
    window: 900,  // 15 minutes
    blockDuration: 900
  },
  perIP: {
    maxAttempts: 10,
    window: 900,
    blockDuration: 1800  // 30 minutes
  }
};
```

### Backend Implementation Steps

1. **Validate input**
2. **Check rate limits** (by email and IP)
3. **Find user by email**
4. **Compare password** with bcrypt
5. **If invalid**: 
   - Increment failed attempts
   - Return 401 (same message for security)
6. **If valid**: 
   - Reset failed attempts counter
7. **Generate tokens** (access + refresh)
8. **Store refresh token** in database with metadata:
   - User ID
   - Token family ID (for rotation)
   - Issued at timestamp
   - Expires at timestamp
   - IP address
   - User agent
9. **Set HttpOnly cookie**
10. **Return user + access token**

---

## 3. POST /auth/logout

### Purpose
Invalidate refresh token and clear user session.

### Request

**Endpoint:** `POST /api/v1/auth/logout`

**Headers:**
```http
Cookie: refreshToken=<token>
```

**Body:** None required

### Response

**Success (200 OK):**
```typescript
interface LogoutResponse {
  success: boolean;
  message: string;
}
```

**Example:**
```json
{
  "success": true,
  "message": "Successfully logged out"
}
```

**Response Headers:**
```http
Set-Cookie: refreshToken=; HttpOnly; Secure; SameSite=Strict; Max-Age=0
```

### Error Responses

**401 Unauthorized:**
```json
{
  "error": "UNAUTHORIZED",
  "message": "No active session found"
}
```

### Backend Implementation Steps

1. **Extract refresh token** from cookie
2. **Verify token signature**
3. **Delete token from database** (marks as revoked)
4. **Clear cookie** by setting Max-Age=0
5. **Return success response**

---

## 4. GET /auth/me

### Purpose
Retrieve information about the currently authenticated user.

### Request

**Endpoint:** `GET /api/v1/auth/me`

**Headers:**
```http
Authorization: Bearer <access_token>
```

**Body:** None

### Response

**Success (200 OK):**
```typescript
interface GetMeResponse {
  user: {
    id: string;
    email: string;
    name: string;
    createdAt: string;
    updatedAt: string;
  };
}
```

**Example:**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "sam@example.com",
    "name": "Sam",
    "createdAt": "2026-01-01T10:00:00Z",
    "updatedAt": "2026-01-06T10:30:00Z"
  }
}
```

### Error Responses

**401 Unauthorized:**
```json
{
  "error": "UNAUTHORIZED",
  "message": "Invalid or expired access token"
}
```

**403 Forbidden:**
```json
{
  "error": "TOKEN_EXPIRED",
  "message": "Access token has expired"
}
```

### Backend Implementation Steps

1. **Extract token** from Authorization header
2. **Verify JWT signature**
3. **Check expiration**
4. **Extract user ID** from token payload
5. **Fetch user** from database
6. **Return user data** (exclude sensitive fields like password hash)

---

## 5. POST /auth/refresh

### Purpose
Issue new access token using a valid refresh token. Implements token rotation for enhanced security.

### Request

**Endpoint:** `POST /api/v1/auth/refresh`

**Headers:**
```http
Cookie: refreshToken=<token>
```

**Body:** None required

### Response

**Success (200 OK):**
```typescript
interface RefreshResponse {
  accessToken: string;
  expiresIn: number;
}
```

**Response Headers:**
```http
Set-Cookie: refreshToken=<new_token>; HttpOnly; Secure; SameSite=Strict; Max-Age=604800
```

> **Note:** Refresh token rotation - a new refresh token is issued to prevent replay attacks.

**Example:**
```json
{
  "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expiresIn": 900
}
```

### Error Responses

**401 Unauthorized:**
```json
{
  "error": "INVALID_REFRESH_TOKEN",
  "message": "Refresh token is invalid or expired"
}
```

**403 Forbidden (Token Reuse Detected):**
```json
{
  "error": "TOKEN_REUSE_DETECTED",
  "message": "Potential security breach detected. Please log in again"
}
```

This occurs when an old refresh token is used after rotation, indicating possible token theft.

### Backend Implementation Steps

1. **Extract refresh token** from cookie
2. **Verify JWT signature**
3. **Check if token exists in database** (not revoked)
4. **Check expiration**
5. **If token was already used**: 
   - Detect reuse attack
   - Revoke entire token family (all tokens from same login)
   - Return 403 error
6. **If valid**:
   - Mark current refresh token as used
   - Generate new access token
   - Generate new refresh token (rotation)
   - Store new refresh token in database
   - Set new cookie with new refresh token
   - Return new access token

---

## Token Structure

### Access Token (JWT)

**Purpose:** Short-lived token for API authorization

**Header:**
```json
{
  "alg": "HS256",
  "typ": "JWT"
}
```

**Payload:**
```typescript
interface AccessTokenPayload {
  sub: string;        // User ID (subject)
  email: string;      // User email
  name: string;       // User name
  iat: number;        // Issued at (Unix timestamp)
  exp: number;        // Expires at (Unix timestamp)
  type: 'access';     // Token type
}
```

**Example Decoded Payload:**
```json
{
  "sub": "550e8400-e29b-41d4-a716-446655440000",
  "email": "sam@example.com",
  "name": "Sam",
  "iat": 1704537000,
  "exp": 1704537900,
  "type": "access"
}
```

**Properties:**
- **Expiration:** 15 minutes
- **Storage:** Memory or localStorage (client-side)
- **Transmission:** Authorization header (`Bearer <token>`)

---

### Refresh Token (JWT)

**Purpose:** Long-lived token for issuing new access tokens

**Payload:**
```typescript
interface RefreshTokenPayload {
  sub: string;           // User ID (subject)
  jti: string;           // Token ID (unique identifier)
  family: string;        // Token family ID (for rotation tracking)
  iat: number;           // Issued at (Unix timestamp)
  exp: number;           // Expires at (Unix timestamp)
  type: 'refresh';       // Token type
}
```

**Example Decoded Payload:**
```json
{
  "sub": "550e8400-e29b-41d4-a716-446655440000",
  "jti": "rtk_abc123xyz",
  "family": "fam_xyz789",
  "iat": 1704537000,
  "exp": 1705141800,
  "type": "refresh"
}
```

**Properties:**
- **Expiration:** 7 days (default) or 30 days (with rememberMe)
- **Storage:** HttpOnly cookie (browser-managed, not accessible via JavaScript)
- **Transmission:** Automatic cookie transmission
- **Security:** HttpOnly, Secure, SameSite=Strict

---

## Database Schema

### Users Table

```sql
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  name VARCHAR(100) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users(email);
```

### Refresh Tokens Table

```sql
CREATE TABLE refresh_tokens (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_id VARCHAR(100) UNIQUE NOT NULL,      -- jti from JWT
  token_family VARCHAR(100) NOT NULL,         -- For rotation tracking
  issued_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,                     -- NULL if active
  used_at TIMESTAMPTZ,                        -- For rotation detection
  ip_address VARCHAR(45),                     -- IPv6 support
  user_agent TEXT,
  
  INDEX idx_token_id (token_id),
  INDEX idx_user_id (user_id),
  INDEX idx_expires_at (expires_at),
  INDEX idx_token_family (token_family)
);

-- Cleanup job: Delete expired refresh tokens
CREATE INDEX idx_refresh_tokens_cleanup ON refresh_tokens(expires_at) 
  WHERE revoked_at IS NULL;
```

### Login Attempts Table

```sql
CREATE TABLE login_attempts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) NOT NULL,
  ip_address VARCHAR(45) NOT NULL,
  attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  success BOOLEAN NOT NULL,
  
  INDEX idx_email_attempted (email, attempted_at),
  INDEX idx_ip_attempted (ip_address, attempted_at)
);

-- Cleanup job: Delete old login attempts (older than 24 hours)
CREATE INDEX idx_login_attempts_cleanup ON login_attempts(attempted_at);
```

### Database Maintenance

**Scheduled Cleanup Jobs:**

1. **Delete Expired Refresh Tokens** (daily):
```sql
DELETE FROM refresh_tokens 
WHERE expires_at < NOW() - INTERVAL '7 days';
```

2. **Delete Old Login Attempts** (daily):
```sql
DELETE FROM login_attempts 
WHERE attempted_at < NOW() - INTERVAL '24 hours';
```

---

## Security Measures

### 1. Password Security

**Hashing:**
- Algorithm: bcrypt
- Cost factor: 12 (configurable via environment variable)
- Automatic salting per password

**Password Requirements:**
- Minimum length: 8 characters
- Maximum length: 128 characters
- Must contain:
  - At least one uppercase letter (A-Z)
  - At least one lowercase letter (a-z)
  - At least one number (0-9)
- Optional: Check against common password lists (e.g., Have I Been Pwned)

### 2. Token Security

**Access Token:**
- Short-lived: 15 minutes
- Stored in memory or localStorage
- Transmitted via Authorization header
- Cannot be revoked (must wait for expiration)

**Refresh Token:**
- Medium-lived: 7-30 days
- Stored in HttpOnly cookie (not accessible via JavaScript)
- Secure flag: Only transmitted over HTTPS
- SameSite=Strict: Prevents CSRF attacks
- Token rotation: New token issued on each refresh
- Can be revoked: Stored in database
- Token family tracking: Detect and prevent reuse attacks

**Token Rotation Strategy:**
1. Client presents valid refresh token
2. Server marks token as "used"
3. Server generates new refresh token
4. If old token used again → Security breach detected → Revoke all tokens in family

### 3. Rate Limiting

**Login Endpoint:**
- Per email: 5 attempts per 15 minutes
- Per IP: 10 attempts per 15 minutes
- Block duration: 15 minutes (email), 30 minutes (IP)

**Refresh Endpoint:**
- Per user: 20 requests per minute
- Per IP: 30 requests per minute

**Register Endpoint:**
- Per IP: 5 registrations per hour

### 4. Additional Security Measures

**Transport Security:**
- HTTPS only in production
- Strict Transport Security (HSTS) header
- Certificate pinning (recommended for mobile apps)

**CSRF Protection:**
- SameSite cookie attribute
- Double-submit cookie pattern (optional additional layer)

**Audit Logging:**
- Log all authentication events
- Store IP address and user agent
- Track failed login attempts
- Alert on suspicious activity (optional)

**Session Management:**
- Multiple device support
- Session listing (view active sessions)
- Remote logout capability (optional)

**Email Notifications:**
- New login from unknown device (optional)
- Password change confirmation
- Suspicious activity alerts (optional)

---

## Environment Variables

### Required Configuration

```bash
# JWT Configuration
JWT_SECRET=<strong-random-secret-minimum-256-bits>
JWT_ACCESS_EXPIRATION=900              # 15 minutes in seconds
JWT_REFRESH_EXPIRATION=604800          # 7 days in seconds
JWT_REFRESH_EXPIRATION_LONG=2592000    # 30 days in seconds (remember me)

# Bcrypt Configuration
BCRYPT_ROUNDS=12                       # Cost factor (10-12 recommended)

# Rate Limiting
LOGIN_MAX_ATTEMPTS=5                   # Per email
LOGIN_WINDOW_SECONDS=900               # 15 minutes
LOGIN_BLOCK_DURATION=900               # 15 minutes

# Cookie Configuration
COOKIE_DOMAIN=yourdomain.com           # Your domain
COOKIE_SECURE=true                     # Use false in development
COOKIE_SAME_SITE=strict                # strict | lax | none

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/taskmanager

# Application
NODE_ENV=production                    # production | development | test
PORT=3000
```

### Security Recommendations

1. **JWT_SECRET**: 
   - Generate using: `openssl rand -base64 64`
   - Never commit to version control
   - Rotate periodically (requires user re-authentication)

2. **BCRYPT_ROUNDS**:
   - Higher = more secure but slower
   - 12 is recommended balance (2-3 seconds per hash)
   - Test on your hardware before deploying

3. **COOKIE_SECURE**:
   - Must be `true` in production (HTTPS required)
   - Can be `false` in development (HTTP allowed)

---

## Client-Side Implementation Plan

### Token Storage Strategy

```typescript
// Option 1: In-memory storage (most secure, lost on refresh)
class TokenManager {
  private accessToken: string | null = null;
  
  setAccessToken(token: string) {
    this.accessToken = token;
  }
  
  getAccessToken(): string | null {
    return this.accessToken;
  }
  
  clearAccessToken() {
    this.accessToken = null;
  }
}

// Option 2: localStorage (persists across tabs, less secure)
const setAccessToken = (token: string) => {
  localStorage.setItem('accessToken', token);
};

const getAccessToken = (): string | null => {
  return localStorage.getItem('accessToken');
};

// Refresh token is automatically handled by browser cookies
```

### Axios HTTP Client Setup

```typescript
import axios from 'axios';

const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL,
  withCredentials: true, // Important: Send cookies with requests
});

// Request interceptor: Add access token to headers
api.interceptors.request.use(
  (config) => {
    const token = getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: Handle token expiration
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    
    // If 401 and haven't retried yet
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      
      try {
        // Try to refresh token
        const { data } = await axios.post(
          `${process.env.REACT_APP_API_URL}/auth/refresh`,
          {},
          { withCredentials: true }
        );
        
        // Update access token
        setAccessToken(data.accessToken);
        
        // Retry original request with new token
        originalRequest.headers.Authorization = `Bearer ${data.accessToken}`;
        return api(originalRequest);
      } catch (refreshError) {
        // Refresh failed, redirect to login
        clearAccessToken();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }
    
    return Promise.reject(error);
  }
);

export default api;
```

### Authentication Hook (React)

```typescript
import { create } from 'zustand';
import api from './api';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => Promise<void>;
  checkAuth: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,
  
  login: async (email, password, rememberMe = false) => {
    const { data } = await api.post('/auth/login', { email, password, rememberMe });
    setAccessToken(data.accessToken);
    set({ user: data.user, isAuthenticated: true });
  },
  
  register: async (email, password, name) => {
    const { data } = await api.post('/auth/register', { email, password, name });
    setAccessToken(data.accessToken);
    set({ user: data.user, isAuthenticated: true });
  },
  
  logout: async () => {
    await api.post('/auth/logout');
    clearAccessToken();
    set({ user: null, isAuthenticated: false });
  },
  
  checkAuth: async () => {
    try {
      const { data } = await api.get('/auth/me');
      set({ user: data.user, isAuthenticated: true, isLoading: false });
    } catch (error) {
      set({ user: null, isAuthenticated: false, isLoading: false });
    }
  },
}));
```

### Protected Route Component

```typescript
import { Navigate } from 'react-router-dom';
import { useAuthStore } from './useAuthStore';

export const ProtectedRoute = ({ children }: { children: React.ReactNode }) => {
  const { isAuthenticated, isLoading } = useAuthStore();
  
  if (isLoading) {
    return <LoadingSpinner />;
  }
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  
  return <>{children}</>;
};
```

---

## Testing Scenarios

### Unit Tests

**Password Management:**
- ✅ Password hashing with bcrypt
- ✅ Password verification (correct/incorrect)
- ✅ Password validation (length, complexity)

**JWT Token Management:**
- ✅ Generate valid access token
- ✅ Generate valid refresh token
- ✅ Verify token signature
- ✅ Detect expired tokens
- ✅ Extract payload from valid token

**Input Validation:**
- ✅ Email format validation
- ✅ Password strength validation
- ✅ Name length validation
- ✅ Handle malformed input gracefully

### Integration Tests

**Authentication Flow:**
- ✅ Register new user → Success
- ✅ Register duplicate email → 409 Conflict
- ✅ Login with valid credentials → Success
- ✅ Login with invalid credentials → 401 Unauthorized
- ✅ Access protected route with valid token → Success
- ✅ Access protected route without token → 401 Unauthorized
- ✅ Access protected route with expired token → 401 Unauthorized

**Token Refresh Flow:**
- ✅ Refresh with valid refresh token → New access token
- ✅ Refresh with invalid refresh token → 401 Unauthorized
- ✅ Refresh with expired refresh token → 401 Unauthorized
- ✅ Refresh with used refresh token → 403 Token Reuse Detected

**Logout Flow:**
- ✅ Logout with valid session → Success
- ✅ Logout clears refresh token cookie
- ✅ Cannot use revoked refresh token

**Rate Limiting:**
- ✅ 5 failed logins → Rate limit triggered
- ✅ Rate limit expires after configured duration
- ✅ Successful login resets rate limit counter

**Token Rotation:**
- ✅ Each refresh issues new refresh token
- ✅ Old refresh token cannot be reused
- ✅ Reuse attempt revokes entire token family

### End-to-End Tests

**Browser Tests:**
- ✅ Complete registration flow in browser
- ✅ Complete login flow in browser
- ✅ Token refresh happens automatically
- ✅ Logout clears session and redirects
- ✅ Cookie handling across same domain
- ✅ Multiple tabs share authentication state

**Offline/Online Scenarios:**
- ✅ Offline → Cannot login (network error)
- ✅ Online → Expired token refreshes automatically
- ✅ Network interruption → Retry refresh on reconnect

**Security Tests:**
- ✅ HttpOnly cookie not accessible via JavaScript
- ✅ Secure cookie only sent over HTTPS
- ✅ SameSite cookie prevents CSRF
- ✅ XSS attempt cannot steal refresh token
- ✅ Rate limiting prevents brute force

### Performance Tests

- ✅ Login endpoint responds within 2 seconds
- ✅ Token refresh responds within 500ms
- ✅ Bcrypt hashing completes within 3 seconds
- ✅ Concurrent requests handled correctly

---

## Future Enhancements

### Planned Features (Phase 2)

1. **OAuth/Social Login**
   - Google Sign-In
   - GitHub Sign-In
   - Apple Sign-In

2. **Email Verification**
   - Send verification email on registration
   - Verify email before full account access
   - Resend verification email

3. **Password Reset**
   - Forgot password flow
   - Reset token via email
   - Secure token generation and validation

4. **Two-Factor Authentication (2FA)**
   - TOTP (Time-based One-Time Password)
   - SMS-based 2FA (optional)
   - Backup codes

5. **Session Management**
   - View active sessions
   - Logout from specific devices
   - Last active timestamp

6. **Security Enhancements**
   - IP whitelisting
   - Device fingerprinting
   - Anomaly detection
   - Account lockout after X failed attempts

---

## Appendix

### Useful Commands

**Generate JWT Secret:**
```bash
openssl rand -base64 64
```

**Generate Password Hash (for testing):**
```bash
node -e "console.log(require('bcryptjs').hashSync('password123', 12))"
```

**Decode JWT Token:**
```bash
echo "YOUR_JWT_TOKEN" | cut -d'.' -f2 | base64 -d | jq
```

### References

- [JWT.io](https://jwt.io/) - JWT debugger and documentation
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [RFC 7519 - JSON Web Token](https://tools.ietf.org/html/rfc7519)
- [bcrypt npm package](https://www.npmjs.com/package/bcryptjs)

---

**Document Version:** 1.0  
**Last Updated:** January 6, 2026  
**Author:** Task Manager Development Team
