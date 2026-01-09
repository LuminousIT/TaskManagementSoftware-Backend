# Tasks API Endpoints Documentation

## Table of Contents
1. [Overview](#overview)
2. [Data Models](#data-models)
3. [Endpoints](#endpoints)
4. [Filtering & Search](#filtering--search)
5. [Pagination & Sorting](#pagination--sorting)
6. [Error Handling](#error-handling)
7. [Validation](#validation)
8. [Database Schema](#database-schema)
9. [Testing](#testing)

---

## Overview

### Base URL
```
/api/v1/tasks
```

### Authentication
All endpoints require Bearer token:
```http
Authorization: Bearer <access_token>
```

### Key Features
- CRUD operations with optimistic locking
- Advanced filtering (status, priority, tags, dates)
- Full-text search across title/description
- Pagination with configurable limits
- Multiple sort options
- Bulk operations for offline sync
- Soft delete with recovery option
- Tag associations

---

## Data Models

### Task

```typescript
interface Task {
  // Identity
  id: string;                    // UUID
  userId: string;                // Owner

  // Content
  title: string;                 // 1-255 chars, required
  description: string | null;    // 0-10000 chars, optional
  
  // Classification  
  status: TaskStatus;            // 'todo' | 'in-progress' | 'done'
  priority: TaskPriority;        // 'low' | 'medium' | 'high' | 'urgent'
  tags: Tag[];                   // Associated tags (populated)
  
  // Scheduling
  dueDate: string | null;        // ISO date (YYYY-MM-DD)
  
  // Metadata
  createdAt: string;             // ISO timestamp
  updatedAt: string;             // ISO timestamp  
  isDeleted: boolean;            // Soft delete flag
  deletedAt: string | null;      // When deleted
  
  // Sync
  version: number;               // Optimistic lock, starts at 1
  lastSyncedAt: string | null;   // Last sync time
  clientId: string;              // Client that last modified
  conflictedWith: string[];      // Conflicting version IDs
}

interface Tag {
  id: string;
  userId: string;
  name: string;
  color: string;                 // Hex color
  createdAt: string;
  updatedAt: string;
}
```

### Request/Response Models

```typescript
// Create
interface CreateTaskRequest {
  title: string;
  description?: string;
  status?: TaskStatus;           // Default: 'todo'
  priority?: TaskPriority;       // Default: 'medium'
  dueDate?: string;              // ISO date
  tags?: string[];               // Tag IDs
  clientId: string;              // Required
  tempId?: string;               // For client mapping
}

// Update
interface UpdateTaskRequest {
  title?: string;
  description?: string | null;
  status?: TaskStatus;
  priority?: TaskPriority;
  dueDate?: string | null;
  tags?: string[];
  version: number;               // Required
  clientId: string;              // Required
}

// List Response
interface GetTasksResponse {
  tasks: Task[];
  pagination: {
    page: number;
    limit: number;
    total: number;
    totalPages: number;
    hasMore: boolean;
  };
  filters: { applied: string[] };
  syncMetadata: {
    serverTime: string;
    latestVersion: number;
  };
}
```

---

## Endpoints

### 1. GET /tasks

**Purpose:** List tasks with filtering, search, pagination, and sorting.

**Query Parameters:**
```typescript
interface GetTasksQuery {
  // Filters
  status?: TaskStatus | TaskStatus[];     // Filter by status(es)
  priority?: TaskPriority | TaskPriority[]; // Filter by priority
  tags?: string | string[];               // Tag IDs (comma or array)
  dueBefore?: string;                     // Tasks due before date
  dueAfter?: string;                      // Tasks due after date
  hasNoDueDate?: boolean;                 // Tasks without due date
  isDeleted?: boolean;                    // Include deleted (default: false)
  
  // Search
  search?: string;                        // Full-text search
  
  // Pagination
  page?: number;                          // Page number (default: 1)
  limit?: number;                         // Per page (default: 50, max: 100)
  
  // Sorting
  sortBy?: 'createdAt' | 'updatedAt' | 'dueDate' | 'priority' | 'title';
  sortOrder?: 'asc' | 'desc';            // Default: 'desc'
  
  // Sync
  lastSyncedAt?: string;                  // Incremental sync
}
```

**Examples:**
```http
GET /tasks
GET /tasks?status=in-progress&priority=high
GET /tasks?search=meeting&sortBy=dueDate&sortOrder=asc
GET /tasks?tags=tag1,tag2&page=2&limit=20
GET /tasks?lastSyncedAt=2026-01-06T10:00:00Z
```

**Response (200):**
```json
{
  "tasks": [ /* Task objects */ ],
  "pagination": {
    "page": 1,
    "limit": 50,
    "total": 42,
    "totalPages": 1,
    "hasMore": false
  },
  "filters": { "applied": ["status:in-progress"] },
  "syncMetadata": {
    "serverTime": "2026-01-06T12:00:00Z",
    "latestVersion": 5
  }
}
```

---

### 2. GET /tasks/:id

**Purpose:** Get single task by ID.

**Path:** `/tasks/{uuid}`

**Response (200):**
```json
{
  "task": { /* Task object */ }
}
```

**Errors:**
- 404: Task not found
- 403: Not authorized to view this task

---

### 3. POST /tasks

**Purpose:** Create new task.

**Request Body:**
```json
{
  "title": "Complete documentation",
  "description": "Write API docs for tasks endpoints",
  "status": "todo",
  "priority": "high",
  "dueDate": "2026-01-15",
  "tags": ["tag_id_1"],
  "clientId": "client_abc123",
  "tempId": "temp_xyz789"
}
```

**Response (201):**
```json
{
  "task": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Complete documentation",
    "version": 1,
    /* ...other fields... */
  },
  "tempId": "temp_xyz789"
}
```

**Errors:**
- 400: Validation error
- 400: Invalid tag IDs

---

### 4. PUT /tasks/:id

**Purpose:** Full update (all fields required).

**Request Body:**
```json
{
  "title": "Updated title",
  "description": "Updated description",
  "status": "in-progress",
  "priority": "high",
  "dueDate": "2026-01-15",
  "tags": ["tag_id_1"],
  "version": 1,
  "clientId": "client_abc123"
}
```

**Response (200) - Success:**
```json
{
  "task": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "version": 2,
    /* ...updated fields... */
  },
  "conflict": { "hasConflict": false }
}
```

**Response (200) - Conflict Detected:**
```json
{
  "task": { /* server version */ },
  "conflict": {
    "hasConflict": true,
    "serverVersion": { /* current state */ },
    "clientVersion": { /* attempted update */ },
    "message": "Task modified by another client"
  }
}
```

**Errors:**
- 404: Task not found
- 409: Version conflict (can also return in 200 with conflict details)

---

### 5. PATCH /tasks/:id

**Purpose:** Partial update (only specified fields).

**Request Body:**
```json
{
  "status": "done",
  "version": 2,
  "clientId": "client_abc123"
}
```

**Response:** Same as PUT

---

### 6. DELETE /tasks/:id

**Purpose:** Delete task (soft or hard).

**Query Parameters:**
```
?version=2&permanent=false
```

**Response (200) - Soft Delete:**
```json
{
  "success": true,
  "deletedAt": "2026-01-06T12:00:00Z",
  "task": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "isDeleted": true,
    "deletedAt": "2026-01-06T12:00:00Z",
    "version": 3
  }
}
```

**Response (200) - Hard Delete:**
```json
{
  "success": true,
  "deletedAt": "2026-01-06T12:00:00Z",
  "message": "Task permanently deleted"
}
```

**Errors:**
- 404: Task not found
- 409: Version conflict

---

### 7. POST /tasks/bulk

**Purpose:** Batch operations for offline sync.

**Request Body:**
```json
{
  "operations": [
    {
      "type": "create",
      "tempId": "temp_1",
      "data": {
        "title": "Offline task",
        "status": "todo",
        "priority": "medium"
      }
    },
    {
      "type": "update",
      "taskId": "550e8400-e29b-41d4-a716-446655440000",
      "version": 2,
      "data": { "status": "done" }
    },
    {
      "type": "delete",
      "taskId": "660f9511-f30c-52e5-b827-557766551111",
      "version": 1
    }
  ],
  "clientId": "client_abc123",
  "timestamp": "2026-01-06T12:00:00Z"
}
```

**Response (200):**
```json
{
  "results": [
    {
      "success": true,
      "tempId": "temp_1",
      "taskId": "770g0622-g41d-63f6-c938-668877662222",
      "task": { /* created task */ }
    },
    {
      "success": true,
      "taskId": "550e8400-e29b-41d4-a716-446655440000",
      "task": { /* updated task */ }
    },
    {
      "success": false,
      "taskId": "660f9511-f30c-52e5-b827-557766551111",
      "error": {
        "code": "CONFLICT",
        "message": "Version mismatch",
        "serverVersion": { /* current version */ }
      }
    }
  ],
  "summary": {
    "total": 3,
    "succeeded": 2,
    "failed": 1,
    "conflicts": 1
  }
}
```

**Limits:**
- Max 100 operations per request
- Non-atomic (each operation independent)

---

## Filtering & Search

### Multiple Filters (AND Logic)
```http
GET /tasks?priority=high&status=in-progress&dueAfter=2026-01-06
```

### Multiple Values (OR Logic)
```http
GET /tasks?status=todo,in-progress
GET /tasks?priority=high,urgent
```

### Special Filters
```http
# No due date
GET /tasks?hasNoDueDate=true

# Deleted tasks
GET /tasks?isDeleted=true

# Tagged with any of these
GET /tasks?tags=tag1,tag2,tag3
```

### Full-Text Search
```http
GET /tasks?search=meeting%20notes
```
- Case-insensitive
- Searches title AND description
- Can combine with filters

---

## Pagination & Sorting

### Pagination
```typescript
// Defaults
page: 1              // 1-indexed
limit: 50            // per page
maxLimit: 100        // maximum allowed
```

**Examples:**
```http
GET /tasks?page=2&limit=20
GET /tasks?page=1&limit=100
```

### Sorting

**Available Fields:**
- `createdAt` - Creation date
- `updatedAt` - Last modified
- `dueDate` - Due date (nulls last)
- `priority` - Priority level
- `title` - Alphabetical
- `status` - Status order

**Order:**
- `asc` - Ascending
- `desc` - Descending (default)

**Examples:**
```http
GET /tasks?sortBy=dueDate&sortOrder=asc
GET /tasks?sortBy=priority&sortOrder=desc
GET /tasks?sortBy=title&sortOrder=asc
```

**Priority Order:** urgent (4) > high (3) > medium (2) > low (1)  
**Status Order:** todo (1) < in-progress (2) < done (3)

---

## Error Handling

### Standard Error Format
```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable message",
  "details": { /* optional */ },
  "timestamp": "2026-01-06T12:00:00Z",
  "path": "/api/v1/tasks"
}
```

### Error Codes

| Status | Error Code | Description |
|--------|------------|-------------|
| 400 | VALIDATION_ERROR | Invalid input |
| 400 | INVALID_TAG | Tag ID doesn't exist |
| 401 | UNAUTHORIZED | Invalid/missing token |
| 403 | FORBIDDEN | No access to resource |
| 404 | TASK_NOT_FOUND | Task doesn't exist |
| 409 | CONFLICT | Version mismatch |
| 413 | PAYLOAD_TOO_LARGE | Request too large |
| 429 | RATE_LIMIT_EXCEEDED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |

### Validation Error Example
```json
{
  "error": "VALIDATION_ERROR",
  "message": "Invalid task data",
  "fields": {
    "title": ["Title is required", "Title max 255 chars"],
    "dueDate": ["Invalid date format. Use YYYY-MM-DD"]
  }
}
```

### Conflict Error Example
```json
{
  "error": "CONFLICT",
  "message": "Task modified by another client",
  "serverVersion": {
    "version": 3,
    "updatedAt": "2026-01-06T11:30:00Z"
  },
  "clientVersion": {
    "version": 1
  }
}
```

---

## Validation

### Task Field Rules

```typescript
const validation = {
  title: {
    required: true,
    minLength: 1,
    maxLength: 255,
    trim: true,
    notOnlyWhitespace: true
  },
  description: {
    required: false,
    maxLength: 10000,
    nullable: true
  },
  status: {
    required: true,
    enum: ['todo', 'in-progress', 'done'],
    default: 'todo'
  },
  priority: {
    required: true,
    enum: ['low', 'medium', 'high', 'urgent'],
    default: 'medium'
  },
  dueDate: {
    required: false,
    format: /^\d{4}-\d{2}-\d{2}$/,  // YYYY-MM-DD
    nullable: true,
    validDate: true
  },
  tags: {
    required: false,
    type: 'array',
    itemType: 'uuid',
    maxItems: 20,
    default: []
  },
  version: {
    required: true,  // for updates
    type: 'integer',
    minimum: 1
  },
  clientId: {
    required: true,
    type: 'string',
    minLength: 1,
    maxLength: 100
  }
};
```

### Error Messages

```typescript
const messages = {
  title: {
    required: 'Title is required',
    maxLength: 'Title must be less than 255 characters',
    notEmpty: 'Title cannot be empty or only whitespace'
  },
  description: {
    maxLength: 'Description must be less than 10000 characters'
  },
  status: {
    invalid: "Status must be 'todo', 'in-progress', or 'done'"
  },
  priority: {
    invalid: "Priority must be 'low', 'medium', 'high', or 'urgent'"
  },
  dueDate: {
    format: 'Date format must be YYYY-MM-DD',
    invalid: 'Invalid date value'
  },
  tags: {
    invalid: 'Tags must be an array of valid UUIDs',
    maxItems: 'Maximum 20 tags allowed per task'
  },
  version: {
    required: 'Version is required for updates',
    invalid: 'Version must be a positive integer'
  }
};
```

---

## Database Schema

### Tasks Table

```sql
CREATE TABLE tasks (
  -- Identity
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  
  -- Content
  title VARCHAR(255) NOT NULL,
  description TEXT,
  
  -- Classification
  status VARCHAR(20) NOT NULL DEFAULT 'todo',
  priority VARCHAR(20) NOT NULL DEFAULT 'medium',
  due_date DATE,
  
  -- Timestamps
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  -- Soft Delete
  is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
  deleted_at TIMESTAMPTZ,
  
  -- Sync
  version INTEGER NOT NULL DEFAULT 1,
  last_synced_at TIMESTAMPTZ,
  client_id VARCHAR(100) NOT NULL,
  
  -- Constraints
  CONSTRAINT valid_status CHECK (status IN ('todo', 'in-progress', 'done')),
  CONSTRAINT valid_priority CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
  CONSTRAINT title_not_empty CHECK (LENGTH(TRIM(title)) > 0)
);

-- Auto-update timestamp trigger
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_tasks_timestamp
  BEFORE UPDATE ON tasks
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at();
```

### Task-Tags Junction Table

```sql
CREATE TABLE task_tags (
  task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  tag_id UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, tag_id)
);

CREATE INDEX idx_task_tags_task ON task_tags(task_id);
CREATE INDEX idx_task_tags_tag ON task_tags(tag_id);
```

### Performance Indexes

```sql
-- Common filters
CREATE INDEX idx_tasks_user_active ON tasks(user_id, is_deleted) 
  WHERE is_deleted = false;

CREATE INDEX idx_tasks_status ON tasks(status) 
  WHERE is_deleted = false;

CREATE INDEX idx_tasks_priority ON tasks(priority) 
  WHERE is_deleted = false;

CREATE INDEX idx_tasks_due_date ON tasks(due_date) 
  WHERE is_deleted = false AND due_date IS NOT NULL;

-- Sorting
CREATE INDEX idx_tasks_created ON tasks(created_at DESC);
CREATE INDEX idx_tasks_updated ON tasks(updated_at DESC);

-- Composite for common queries
CREATE INDEX idx_tasks_user_status ON tasks(user_id, status, updated_at DESC) 
  WHERE is_deleted = false;

-- Full-text search (PostgreSQL)
CREATE INDEX idx_tasks_search ON tasks 
  USING gin(to_tsvector('english', title || ' ' || COALESCE(description, '')));

-- Sync queries
CREATE INDEX idx_tasks_sync ON tasks(user_id, updated_at DESC, is_deleted);
```

---

## Testing

### Unit Tests

**Validation:**
- ✅ Valid data passes
- ✅ Missing required fields rejected
- ✅ Invalid enums rejected
- ✅ Invalid dates rejected
- ✅ Exceeding max lengths rejected
- ✅ Invalid tag IDs rejected

**Business Logic:**
- ✅ Defaults applied correctly
- ✅ Version increments on update
- ✅ Soft delete sets flags
- ✅ Tags associated correctly

### Integration Tests

**CRUD:**
- ✅ Create → 201 with task
- ✅ Get by ID → 200 with task
- ✅ Get non-existent → 404
- ✅ Update → 200 with updated task
- ✅ Update wrong version → 409
- ✅ Soft delete → 200 with deleted task
- ✅ Hard delete → 200, task removed

**Filtering:**
- ✅ Filter by status
- ✅ Filter by priority
- ✅ Filter by date range
- ✅ Filter by tags
- ✅ Multiple filters (AND)
- ✅ Multiple values (OR)
- ✅ hasNoDueDate works

**Search:**
- ✅ Search in title
- ✅ Search in description
- ✅ Case-insensitive
- ✅ Combined with filters

**Pagination:**
- ✅ Default pagination
- ✅ Custom page/limit
- ✅ Total count accurate
- ✅ hasMore flag correct

**Sorting:**
- ✅ Sort by each field
- ✅ Asc/desc order
- ✅ Nulls handled correctly
- ✅ Default sort applied

**Bulk Operations:**
- ✅ Multiple creates
- ✅ Mixed operations
- ✅ Partial failures
- ✅ Conflicts reported
- ✅ TempId mapping

**Authorization:**
- ✅ User sees only own tasks
- ✅ Cannot access others' tasks
- ✅ Invalid token → 401

**Optimistic Locking:**
- ✅ Concurrent updates detected
- ✅ Version increments
- ✅ Conflict data returned

### Performance Tests

- ✅ List 1000+ tasks < 500ms
- ✅ Search 10K+ tasks < 1s
- ✅ Bulk 50 tasks < 3s
- ✅ Indexes used correctly

### Edge Cases

- ✅ Update deleted task → 404
- ✅ Invalid tag ID → 400
- ✅ Delete deleted task → 404
- ✅ Max description (10000) → OK
- ✅ Over max description → 400
- ✅ Empty tags → Clears all
- ✅ Null dueDate → Clears date

---

## Rate Limiting

```typescript
const rateLimits = {
  'GET /tasks': { limit: 100, window: 60 },
  'GET /tasks/:id': { limit: 200, window: 60 },
  'POST /tasks': { limit: 50, window: 60 },
  'PUT /tasks/:id': { limit: 100, window: 60 },
  'PATCH /tasks/:id': { limit: 100, window: 60 },
  'DELETE /tasks/:id': { limit: 50, window: 60 },
  'POST /tasks/bulk': { limit: 20, window: 60 }
};
```

### Rate Limit Headers
```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1704540000
```

---

## Security

### Authorization
- JWT token required
- User can only access own tasks
- Verify ownership on all operations

### Input Sanitization
- Parameterized queries (SQL injection prevention)
- Type validation
- Length limits enforced
- Enum validation

### Data Protection
- HTTPS only in production
- CORS configured
- Request size limits (max 1MB)
- Rate limiting

---

## Client SDK Example

```typescript
import axios from 'axios';

const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL,
  withCredentials: true,
});

// Add auth token
api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const taskAPI = {
  getTasks: (params?: GetTasksQuery) => 
    api.get<GetTasksResponse>('/tasks', { params }),
  
  getTask: (id: string) => 
    api.get<{ task: Task }>(`/tasks/${id}`),
  
  createTask: (data: CreateTaskRequest) => 
    api.post<{ task: Task; tempId?: string }>('/tasks', data),
  
  updateTask: (id: string, data: UpdateTaskRequest) => 
    api.put<UpdateTaskResponse>(`/tasks/${id}`, data),
  
  patchTask: (id: string, data: Partial<UpdateTaskRequest>) => 
    api.patch<UpdateTaskResponse>(`/tasks/${id}`, data),
  
  deleteTask: (id: string, version: number, permanent = false) => 
    api.delete<DeleteTaskResponse>(`/tasks/${id}`, { 
      params: { version, permanent } 
    }),
  
  bulkOperations: (data: BulkOperationRequest) => 
    api.post<BulkOperationResponse>('/tasks/bulk', data),
};
```

---

**Document Version:** 1.0  
**Last Updated:** January 6, 2026  
**Related Documents:**
- [Authentication Plan](./authentication-plan.md)
- [Sync Endpoints Plan](./sync-endpoints.md) (Coming next)
- [Tags Endpoints Plan](./tags-endpoints.md) (Coming next)
