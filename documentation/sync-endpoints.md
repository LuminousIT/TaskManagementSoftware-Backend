# Sync API Endpoints Documentation

## Table of Contents
1. [Understanding Sync](#understanding-sync)
2. [Sync Architecture](#sync-architecture)
3. [Conflict Resolution Strategy](#conflict-resolution-strategy)
4. [Overview](#overview)
5. [Data Models](#data-models)
6. [Endpoints](#endpoints)
7. [Sync Flows](#sync-flows)
8. [Error Handling](#error-handling)
9. [Testing](#testing)
10. [Best Practices](#best-practices)

---

## Understanding Sync

### What Is Sync?

**Sync (synchronization) is the process of keeping data consistent between multiple devices and the server when working offline-first.**

In our system, sync solves this problem:
```
Device A (offline):           Device B (offline):
- Create Task 1               - Create Task 2
- Edit Task 3                 - Edit Task 3 (different changes!)
- Delete Task 4               - Edit Task 4

[Both go online]

Server must:
1. Accept both new tasks (1 and 2)
2. Detect conflict on Task 3
3. Handle delete vs edit conflict on Task 4
4. Maintain data consistency
```

### Why Sync Is Critical for Our System

#### 1. Offline-First Architecture

Users should work seamlessly offline:
```
User Flow:
1. Open app on subway (no internet) ✓
2. Create 5 tasks ✓
3. Edit 3 existing tasks ✓
4. Delete 2 tasks ✓
5. Go online → All changes sync automatically ✓
```

Without sync, users would lose work or need constant internet.

#### 2. Multi-Device Support

Same user, multiple devices:
```
Monday 9 AM - Laptop:        Monday 10 AM - Phone:
Create "Review PR #123"      Create "Buy groceries"

Monday 11 AM - Both online:
→ Sync happens automatically
→ Both devices have both tasks
```

#### 3. Collaboration Ready (Future)

Foundation for multi-user collaboration:
```
User A creates task         User B edits same task
↓                          ↓
Sync detects conflict → Resolution UI
```

### Key Sync Concepts

#### Last Write Wins (LWW)
```
Device A: Update task at 10:00 AM
Device B: Update task at 10:05 AM

Server keeps: Device B's version (latest timestamp)
```

#### Optimistic Locking
```
Device A: Has task version 1, updates it
Device B: Has task version 1, updates it

Server: Detects conflict (both based on version 1)
Resolution: Manual or automatic merge
```

#### Operational Transform
```
Device A: Insert "Hello" at position 0
Device B: Insert "World" at position 0

Server: Transforms operations to apply both
Result: "HelloWorld" or "WorldHello" (order preserved)
```

**We're using Optimistic Locking** - simpler, good enough for task management.

---

## Sync Architecture

### Three-Phase Sync Process

```
┌─────────────────────────────────────────────────────────┐
│                    SYNC PROCESS                         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Phase 1: PUSH (Upload Local Changes)                  │
│  ┌─────────────────────────────────────┐               │
│  │ Client → Server                      │               │
│  │ - Send queued operations             │               │
│  │ - Server validates each operation    │               │
│  │ - Server applies or rejects          │               │
│  │ - Returns conflicts if any           │               │
│  └─────────────────────────────────────┘               │
│                                                         │
│  Phase 2: RESOLVE (Handle Conflicts)                   │
│  ┌─────────────────────────────────────┐               │
│  │ Client decides resolution            │               │
│  │ - Show both versions to user         │               │
│  │ - User picks: local, remote, merge   │               │
│  │ - Send resolution to server          │               │
│  └─────────────────────────────────────┘               │
│                                                         │
│  Phase 3: PULL (Download Remote Changes)               │
│  ┌─────────────────────────────────────┐               │
│  │ Server → Client                      │               │
│  │ - Get changes since last sync        │               │
│  │ - Apply to local database            │               │
│  │ - Update lastSyncedAt timestamp      │               │
│  └─────────────────────────────────────┘               │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### Sync Queue (Client-Side)

Every offline operation is queued:

```typescript
interface SyncOperation {
  id: string;                    // Unique operation ID
  type: 'create' | 'update' | 'delete';
  entity: 'task' | 'tag';
  entityId?: string;             // Server ID (null for creates)
  tempId?: string;               // Client temp ID (for creates)
  payload: any;                  // Operation data
  timestamp: string;             // When operation occurred
  version?: number;              // For optimistic locking
  synced: boolean;               // Whether successfully synced
  retryCount: number;            // Number of retry attempts
  error?: string;                // Last error message
  clientId: string;              // Which client made this change
}
```

**Example Queue:**
```typescript
syncQueue = [
  {
    id: "op_1",
    type: "create",
    entity: "task",
    tempId: "temp_abc",
    payload: { title: "Buy milk", status: "todo" },
    timestamp: "2026-01-06T10:00:00Z",
    synced: false,
    retryCount: 0,
    clientId: "client_xyz"
  },
  {
    id: "op_2",
    type: "update",
    entity: "task",
    entityId: "task_123",
    payload: { status: "done" },
    version: 2,
    timestamp: "2026-01-06T10:05:00Z",
    synced: false,
    retryCount: 0,
    clientId: "client_xyz"
  }
]
```

### Incremental Sync

Only sync changes since last sync:

```typescript
// First sync (full)
GET /sync/pull?lastSyncedAt=null
→ Returns all tasks and tags

// Subsequent syncs (incremental)
GET /sync/pull?lastSyncedAt=2026-01-06T10:00:00Z
→ Returns only tasks/tags modified after 10:00 AM
```

**Efficiency:**
```
Full sync: 1000 tasks × 2KB = 2MB
Incremental sync: 5 changed tasks × 2KB = 10KB

200x more efficient!
```

---

## Conflict Resolution Strategy

### When Do Conflicts Occur?

```
Time: 10:00 AM
├─ Server: Task version 1 { title: "Buy groceries", status: "todo" }
│
├─ 10:05 AM - Device A (offline): 
│  Update to version 2 { status: "done" }
│
├─ 10:10 AM - Device B (offline):
│  Update to version 2 { title: "Buy milk and bread" }
│
└─ 10:15 AM - Both devices sync
   CONFLICT! Both claim to be version 2 based on version 1
```

### Conflict Detection

**Optimistic Locking Check:**
```typescript
// Client sends update
PUT /tasks/task_123 {
  title: "Buy milk and bread",
  version: 1,  // Client thinks this is current version
  clientId: "device_b"
}

// Server checks
if (serverVersion !== clientVersion) {
  return CONFLICT {
    serverVersion: { version: 2, status: "done", ... },
    clientVersion: { version: 1, title: "Buy milk and bread", ... }
  }
}
```

### Resolution Strategies

#### 1. Last Write Wins (LWW)
```typescript
// Compare timestamps
if (clientTimestamp > serverTimestamp) {
  accept(clientVersion);
} else {
  reject(clientVersion);
}
```

**Pros:** Simple, automatic
**Cons:** Can lose data

#### 2. Manual Resolution (Our Approach)
```typescript
// Return both versions to client
{
  conflict: {
    hasConflict: true,
    serverVersion: { /* latest on server */ },
    clientVersion: { /* what client tried to apply */ },
    baseVersion: { /* common ancestor */ }
  }
}

// User chooses:
// - Keep Local (client version)
// - Keep Remote (server version)  
// - Merge Both (manual merge)
```

**Pros:** No data loss, user control
**Cons:** Requires user interaction

#### 3. Three-Way Merge
```typescript
// Compare against common ancestor
baseVersion:   { title: "Buy groceries", status: "todo" }
serverVersion: { title: "Buy groceries", status: "done" }
clientVersion: { title: "Buy milk", status: "todo" }

// Merge non-conflicting changes
merged: { title: "Buy milk", status: "done" }
```

**Pros:** Automatic, preserves both changes
**Cons:** Complex, not always possible

### Our Implementation

**Default Strategy:** Manual resolution with suggestions

```typescript
// Detect conflict
if (hasConflict) {
  // Show user both versions
  showConflictDialog({
    yours: clientVersion,
    theirs: serverVersion,
    base: baseVersion,
    
    // Suggest resolution
    suggestion: autoMerge(base, client, server),
    
    // Let user decide
    options: ['Keep Yours', 'Keep Theirs', 'Merge', 'View Details']
  });
}
```

---

## Overview

### Base URL
```
/api/v1/sync
```

### Authentication
All endpoints require Bearer token:
```http
Authorization: Bearer <access_token>
```

### Key Features
- Push local changes to server (batch operations)
- Pull remote changes from server (incremental)
- Conflict detection and resolution
- Idempotent operations (retry-safe)
- Operation ordering preservation
- Client identification for multi-device support

---

## Data Models

### Sync Operation (Client → Server)

```typescript
interface SyncOperation {
  id: string;                    // Operation ID (for idempotency)
  type: 'create' | 'update' | 'delete';
  entity: 'task' | 'tag';
  entityId?: string;             // Server ID (null for creates)
  tempId?: string;               // Client temp ID (for creates)
  payload: any;                  // Operation-specific data
  timestamp: string;             // ISO 8601 when operation occurred
  version?: number;              // Current version (for updates/deletes)
  clientId: string;              // Client identifier
}
```

### Sync Change (Server → Client)

```typescript
interface SyncChange {
  type: 'create' | 'update' | 'delete';
  entity: 'task' | 'tag';
  data: Task | Tag;              // Full entity data
  changedBy: string;             // Which client made the change
  timestamp: string;             // When change occurred
}
```

### Conflict Information

```typescript
interface Conflict {
  entityType: 'task' | 'tag';
  entityId: string;
  serverVersion: Task | Tag;     // Current state on server
  clientVersion: Partial<Task | Tag>;  // What client tried to apply
  baseVersion?: Task | Tag;      // Common ancestor (if available)
  conflictFields: string[];      // Which fields conflict
  timestamp: string;
}
```

---

## Endpoints

### 1. POST /sync/push

**Purpose:** Upload local changes (operations) to the server.

**Request Body:**
```typescript
interface PushRequest {
  operations: SyncOperation[];
  lastSyncedAt?: string;         // Last successful sync timestamp
  clientId: string;              // Device/client identifier
  deviceInfo?: {
    type: 'web' | 'mobile' | 'desktop';
    platform: string;            // "Chrome 120", "iOS 17", etc.
  };
}
```

**Example:**
```json
{
  "operations": [
    {
      "id": "op_abc123",
      "type": "create",
      "entity": "task",
      "tempId": "temp_xyz789",
      "payload": {
        "title": "Buy groceries",
        "status": "todo",
        "priority": "medium",
        "tags": ["tag_1"]
      },
      "timestamp": "2026-01-06T10:00:00Z",
      "clientId": "client_device_a"
    },
    {
      "id": "op_def456",
      "type": "update",
      "entity": "task",
      "entityId": "task_123",
      "payload": { "status": "done" },
      "version": 2,
      "timestamp": "2026-01-06T10:05:00Z",
      "clientId": "client_device_a"
    },
    {
      "id": "op_ghi789",
      "type": "delete",
      "entity": "task",
      "entityId": "task_456",
      "version": 1,
      "timestamp": "2026-01-06T10:10:00Z",
      "clientId": "client_device_a"
    }
  ],
  "lastSyncedAt": "2026-01-06T09:00:00Z",
  "clientId": "client_device_a",
  "deviceInfo": {
    "type": "web",
    "platform": "Chrome 120"
  }
}
```

**Response (200 OK):**
```typescript
interface PushResponse {
  accepted: Array<{
    operationId: string;
    entityId: string;            // Server-assigned ID
    tempId?: string;             // Echo back for mapping
    entity: Task | Tag;          // Full synced entity
    version: number;             // New version number
  }>;
  
  rejected: Array<{
    operationId: string;
    reason: 'CONFLICT' | 'VALIDATION_ERROR' | 'NOT_FOUND' | 'DEPENDENCY_ERROR';
    error: string;
    serverVersion?: Task | Tag;  // Current server state
  }>;
  
  conflicts: Conflict[];
  
  summary: {
    total: number;
    accepted: number;
    rejected: number;
    conflicts: number;
  };
  
  serverTime: string;            // Current server timestamp
  nextPullTime?: string;         // Suggested time for next pull
}
```

**Example Response:**
```json
{
  "accepted": [
    {
      "operationId": "op_abc123",
      "entityId": "task_789",
      "tempId": "temp_xyz789",
      "entity": {
        "id": "task_789",
        "title": "Buy groceries",
        "status": "todo",
        "priority": "medium",
        "tags": ["tag_1"],
        "version": 1,
        "createdAt": "2026-01-06T10:00:00Z",
        "updatedAt": "2026-01-06T10:00:00Z"
      },
      "version": 1
    },
    {
      "operationId": "op_ghi789",
      "entityId": "task_456",
      "entity": {
        "id": "task_456",
        "isDeleted": true,
        "deletedAt": "2026-01-06T10:10:00Z",
        "version": 2
      },
      "version": 2
    }
  ],
  "rejected": [
    {
      "operationId": "op_def456",
      "reason": "CONFLICT",
      "error": "Task has been modified by another client",
      "serverVersion": {
        "id": "task_123",
        "status": "in-progress",
        "version": 3,
        "updatedAt": "2026-01-06T10:03:00Z",
        "clientId": "client_device_b"
      }
    }
  ],
  "conflicts": [
    {
      "entityType": "task",
      "entityId": "task_123",
      "serverVersion": {
        "id": "task_123",
        "status": "in-progress",
        "version": 3
      },
      "clientVersion": {
        "status": "done",
        "version": 2
      },
      "baseVersion": {
        "status": "todo",
        "version": 2
      },
      "conflictFields": ["status"],
      "timestamp": "2026-01-06T10:15:00Z"
    }
  ],
  "summary": {
    "total": 3,
    "accepted": 2,
    "rejected": 1,
    "conflicts": 1
  },
  "serverTime": "2026-01-06T10:15:00Z",
  "nextPullTime": "2026-01-06T10:15:00Z"
}
```

**Behavior:**
- Operations processed in order provided
- Each operation is independent (partial success possible)
- Idempotent: Same operation ID can be sent multiple times safely
- Conflicts returned but don't block other operations

**Errors:**
- 400: Invalid request format
- 401: Unauthorized
- 413: Too many operations (max 100 per request)
- 429: Rate limit exceeded

---

### 2. POST /sync/pull

**Purpose:** Download changes from server since last sync.

**Request Body:**
```typescript
interface PullRequest {
  lastSyncedAt?: string;         // Get changes after this time
  clientId: string;              // Don't return own changes
  entities?: Array<'task' | 'tag'>;  // Filter by entity type
  limit?: number;                // Max changes to return (default: 100)
}
```

**Example:**
```json
{
  "lastSyncedAt": "2026-01-06T10:00:00Z",
  "clientId": "client_device_a",
  "entities": ["task", "tag"],
  "limit": 100
}
```

**Response (200 OK):**
```typescript
interface PullResponse {
  changes: SyncChange[];
  
  deletions: Array<{
    entityType: 'task' | 'tag';
    entityId: string;
    deletedAt: string;
  }>;
  
  metadata: {
    serverTime: string;          // Current server time
    hasMore: boolean;            // More changes available
    changeCount: number;         // Total changes in this response
    oldestChange?: string;       // Timestamp of oldest change
    newestChange?: string;       // Timestamp of newest change
  };
}
```

**Example Response:**
```json
{
  "changes": [
    {
      "type": "create",
      "entity": "task",
      "data": {
        "id": "task_999",
        "title": "Review PR #456",
        "status": "todo",
        "priority": "high",
        "tags": ["tag_2"],
        "version": 1,
        "createdAt": "2026-01-06T10:05:00Z",
        "updatedAt": "2026-01-06T10:05:00Z",
        "clientId": "client_device_b"
      },
      "changedBy": "client_device_b",
      "timestamp": "2026-01-06T10:05:00Z"
    },
    {
      "type": "update",
      "entity": "task",
      "data": {
        "id": "task_123",
        "title": "Updated title",
        "status": "in-progress",
        "version": 4,
        "updatedAt": "2026-01-06T10:08:00Z",
        "clientId": "client_device_b"
      },
      "changedBy": "client_device_b",
      "timestamp": "2026-01-06T10:08:00Z"
    }
  ],
  "deletions": [
    {
      "entityType": "task",
      "entityId": "task_777",
      "deletedAt": "2026-01-06T10:12:00Z"
    }
  ],
  "metadata": {
    "serverTime": "2026-01-06T10:15:00Z",
    "hasMore": false,
    "changeCount": 2,
    "oldestChange": "2026-01-06T10:05:00Z",
    "newestChange": "2026-01-06T10:12:00Z"
  }
}
```

**Behavior:**
- Returns all changes since `lastSyncedAt`
- Excludes changes made by requesting client (no echo)
- If `lastSyncedAt` is null, returns all data (full sync)
- Ordered by timestamp (oldest first)
- Paginated if more than `limit` changes

**Errors:**
- 400: Invalid request
- 401: Unauthorized

---

### 3. GET /sync/status

**Purpose:** Check sync status and pending operations.

**Query Parameters:**
```typescript
interface StatusQuery {
  clientId: string;
}
```

**Example:**
```http
GET /sync/status?clientId=client_device_a
```

**Response (200 OK):**
```typescript
interface StatusResponse {
  lastSyncedAt: string;          // When client last synced
  serverTime: string;            // Current server time
  pendingChanges: {
    tasks: number;               // Number of changed tasks
    tags: number;                // Number of changed tags
  };
  clientInfo: {
    clientId: string;
    lastSeen: string;            // Last activity from this client
    deviceType?: string;
  };
  syncHealth: 'healthy' | 'behind' | 'conflict';
  needsSync: boolean;
}
```

**Example Response:**
```json
{
  "lastSyncedAt": "2026-01-06T10:00:00Z",
  "serverTime": "2026-01-06T10:15:00Z",
  "pendingChanges": {
    "tasks": 5,
    "tags": 1
  },
  "clientInfo": {
    "clientId": "client_device_a",
    "lastSeen": "2026-01-06T10:00:00Z",
    "deviceType": "web"
  },
  "syncHealth": "behind",
  "needsSync": true
}
```

---

### 4. POST /sync/resolve

**Purpose:** Submit conflict resolution decision.

**Request Body:**
```typescript
interface ResolveRequest {
  entityType: 'task' | 'tag';
  entityId: string;
  resolution: {
    strategy: 'use-local' | 'use-remote' | 'merge';
    mergedData?: Partial<Task | Tag>;  // Required if strategy is 'merge'
  };
  serverVersion: number;         // Version being resolved
  clientVersion: number;         // Version client had
  clientId: string;
}
```

**Example:**
```json
{
  "entityType": "task",
  "entityId": "task_123",
  "resolution": {
    "strategy": "merge",
    "mergedData": {
      "title": "Buy milk and bread",
      "status": "done"
    }
  },
  "serverVersion": 3,
  "clientVersion": 2,
  "clientId": "client_device_a"
}
```

**Response (200 OK):**
```typescript
interface ResolveResponse {
  success: boolean;
  entity: Task | Tag;            // Resolved entity
  version: number;               // New version number
  message: string;
}
```

**Example Response:**
```json
{
  "success": true,
  "entity": {
    "id": "task_123",
    "title": "Buy milk and bread",
    "status": "done",
    "version": 4,
    "updatedAt": "2026-01-06T10:20:00Z"
  },
  "version": 4,
  "message": "Conflict resolved successfully"
}
```

**Errors:**
- 404: Entity not found
- 409: Conflict already resolved or new conflict exists
- 400: Invalid resolution data

---

### 5. POST /sync/full

**Purpose:** Perform full bidirectional sync (push + pull in one request).

**Request Body:**
```typescript
interface FullSyncRequest {
  push: {
    operations: SyncOperation[];
  };
  pull: {
    lastSyncedAt?: string;
  };
  clientId: string;
}
```

**Response (200 OK):**
```typescript
interface FullSyncResponse {
  push: PushResponse;
  pull: PullResponse;
  syncCompleted: boolean;
  serverTime: string;
}
```

**Behavior:**
- Executes push first, then pull
- More efficient than two separate requests
- Atomic: both succeed or both fail

---

## Sync Flows

### Initial Sync (First Time)

```
1. User opens app (never synced before)
   
2. Client: POST /sync/pull { lastSyncedAt: null }
   
3. Server: Returns all tasks and tags
   
4. Client: 
   - Saves to IndexedDB
   - Updates lastSyncedAt
   - Displays data to user
```

### Background Sync (Periodic)

```
Every 30 seconds (if online):

1. Client: GET /sync/status
   
2. Server: { needsSync: true, pendingChanges: 3 }
   
3. Client: POST /sync/pull { lastSyncedAt: "..." }
   
4. Server: Returns 3 changed tasks
   
5. Client: 
   - Updates local database
   - Refreshes UI
   - Updates lastSyncedAt
```

### Offline → Online Sync

```
User goes offline:
1. Create Task A (queued)
2. Update Task B (queued)
3. Delete Task C (queued)

User goes online:
1. Client: POST /sync/push { operations: [A, B, C] }
   
2. Server: 
   - A: Accepted ✓
   - B: Conflict ✗
   - C: Accepted ✓
   
3. Client:
   - Mark A and C as synced
   - Show conflict UI for B
   - User resolves conflict
   
4. Client: POST /sync/resolve { resolution for B }
   
5. Server: Applies resolution
   
6. Client: POST /sync/pull { get any other changes }
   
7. Complete!
```

### Conflict Resolution Flow

```
1. Detect conflict during push
   
2. Server returns:
   {
     conflict: {
       serverVersion: { status: "in-progress" },
       clientVersion: { status: "done" },
       baseVersion: { status: "todo" }
     }
   }
   
3. Client shows dialog:
   ┌──────────────────────────────────┐
   │ Conflict Detected                │
   ├──────────────────────────────────┤
   │ This task was modified on        │
   │ another device.                  │
   │                                  │
   │ Your version:                    │
   │ Status: Done                     │
   │                                  │
   │ Other device:                    │
   │ Status: In Progress              │
   │                                  │
   │ [Keep Mine] [Keep Theirs] [Merge]│
   └──────────────────────────────────┘
   
4. User chooses "Keep Mine"
   
5. Client: POST /sync/resolve {
     strategy: "use-local",
     resolution: { status: "done" }
   }
   
6. Server: Applies resolution, returns updated task
   
7. Client: Updates local DB, dismisses dialog
```

---

## Error Handling

### Sync Error Types

```typescript
type SyncErrorCode = 
  | 'NETWORK_ERROR'           // No internet connection
  | 'SERVER_ERROR'            // Server returned 5xx
  | 'CONFLICT'                // Version mismatch
  | 'VALIDATION_ERROR'        // Invalid data
  | 'NOT_FOUND'               // Entity doesn't exist
  | 'DEPENDENCY_ERROR'        // Referenced entity missing
  | 'QUOTA_EXCEEDED'          // Too much data
  | 'RATE_LIMIT_EXCEEDED'     // Too many requests
  | 'UNAUTHORIZED';           // Auth token expired
```

### Retry Strategy

```typescript
const retryConfig = {
  maxRetries: 3,
  backoff: 'exponential',      // 1s, 2s, 4s, 8s
  retryableErrors: [
    'NETWORK_ERROR',
    'SERVER_ERROR',
    'RATE_LIMIT_EXCEEDED'
  ],
  nonRetryableErrors: [
    'VALIDATION_ERROR',
    'NOT_FOUND',
    'UNAUTHORIZED'
  ]
};
```

### Error Response Format

```json
{
  "error": "CONFLICT",
  "message": "Task has been modified by another client",
  "entityType": "task",
  "entityId": "task_123",
  "details": {
    "serverVersion": 3,
    "clientVersion": 2
  },
  "timestamp": "2026-01-06T10:15:00Z",
  "retryable": false
}
```

---

## Testing

### Unit Tests

**Conflict Detection:**
- ✅ Detect version mismatch
- ✅ Identify conflicting fields
- ✅ Generate conflict metadata

**Operation Processing:**
- ✅ Process creates correctly
- ✅ Process updates correctly
- ✅ Process deletes correctly
- ✅ Handle invalid operations

**Idempotency:**
- ✅ Same operation ID twice → Same result
- ✅ Duplicate creates handled
- ✅ Out-of-order operations handled

### Integration Tests

**Push Operations:**
- ✅ Push single create → Success
- ✅ Push single update → Success
- ✅ Push single delete → Success
- ✅ Push multiple operations → Partial success possible
- ✅ Push with conflict → Returns conflict
- ✅ Push with invalid data → Returns error

**Pull Changes:**
- ✅ Pull with lastSyncedAt → Returns incremental changes
- ✅ Pull without lastSyncedAt → Returns all data
- ✅ Pull excludes own changes
- ✅ Pull handles pagination
- ✅ Pull includes deletions

**Conflict Resolution:**
- ✅ Resolve with use-local → Applies client version
- ✅ Resolve with use-remote → Keeps server version
- ✅ Resolve with merge → Applies merged version
- ✅ Invalid resolution → Returns error

**Full Sync:**
- ✅ Push + Pull in sequence
- ✅ Conflicts handled mid-flow
- ✅ State consistent after sync

### End-to-End Tests

**Offline Scenario:**
- ✅ Go offline
- ✅ Create 10 tasks
- ✅ Edit 5 tasks
- ✅ Delete 3 tasks
- ✅ Go online
- ✅ All changes sync
- ✅ No data loss

**Multi-Device:**
- ✅ Device A creates task
- ✅ Device B pulls, sees task
- ✅ Device B edits task
- ✅ Device A pulls, sees edit
- ✅ Bidirectional sync works

**Conflict Scenario:**
- ✅ Both devices offline
- ✅ Edit same task differently
- ✅ Both sync
- ✅ Conflict detected
- ✅ User resolves
- ✅ Resolution syncs to other device

### Performance Tests

- ✅ Push 100 operations < 3s
- ✅ Pull 1000 changes < 2s
- ✅ Full sync with 500 tasks < 5s
- ✅ Conflict detection < 100ms

---

## Best Practices

### Client-Side

#### 1. Queue Everything
```typescript
// Don't try to sync immediately
await createTaskLocally(task);  // Save to IndexedDB
queueForSync({ type: 'create', ... });  // Add to sync queue

// Sync in background
syncManager.schedulSync();
```

#### 2. Update UI Optimistically
```typescript
// Update UI immediately
updateTaskInUI(taskId, newStatus);

// Queue sync
queueForSync({ type: 'update', ... });

// If sync fails, rollback UI
if (!syncSuccess) {
  revertTaskInUI(taskId, oldStatus);
}
```

#### 3. Handle Conflicts Gracefully
```typescript
if (syncResponse.conflicts.length > 0) {
  // Don't block UI
  showConflictBadge(conflictCount);
  
  // Let user resolve when ready
  onClickConflictBadge(() => {
    showConflictResolutionDialog(conflicts);
  });
}
```

#### 4. Batch Operations
```typescript
// Don't sync after every operation
const operations = [];

createTask(task1);  // operations.push(...)
createTask(task2);  // operations.push(...)
updateTask(task3);  // operations.push(...)

// Sync all at once
syncManager.push(operations);
```

#### 5. Monitor Sync Health
```typescript
setInterval(async () => {
  const status = await getSyncStatus();
  
  if (status.needsSync) {
    performSync();
  }
  
  if (status.syncHealth === 'conflict') {
    notifyUser('Conflicts need resolution');
  }
}, 30000);  // Every 30 seconds
```

### Server-Side

#### 1. Idempotency Keys
```typescript
// Track processed operations
const processedOps = new Set();

for (const op of operations) {
  if (processedOps.has(op.id)) {
    continue;  // Skip duplicate
  }
  
  await processOperation(op);
  processedOps.add(op.id);
}
```

#### 2. Transaction Safety
```typescript
// Use database transactions
await db.transaction(async (trx) => {
  for (const op of operations) {
    await applyOperation(op, trx);
  }
  // All or nothing
});
```

#### 3. Audit Logging
```typescript
// Log all sync operations
await logSyncEvent({
  clientId,
  operation: op.type,
  entityType: op.entity,
  entityId: op.entityId,
  timestamp: now(),
  result: 'success' | 'conflict' | 'error'
});
```

#### 4. Rate Limiting Per Client
```typescript
const rateLimits = {
  'POST /sync/push': {
    perClient: 20,     // 20 pushes per client per minute
    window: 60
  }
};
```

---

## Security Considerations

### 1. Validate Ownership
```typescript
// Ensure user owns the entity
if (task.userId !== authenticatedUserId) {
  throw new ForbiddenError();
}
```

### 2. Prevent Replay Attacks
```typescript
// Check operation timestamp
if (operation.timestamp > now() + 5_minutes) {
  throw new Error('Operation timestamp too far in future');
}

if (operation.timestamp < now() - 1_day) {
  throw new Error('Operation timestamp too old');
}
```

### 3. Client ID Validation
```typescript
// Generate secure client IDs
const clientId = `client_${userId}_${uuid()}`;

// Verify client belongs to user
if (!clientBelongsToUser(clientId, userId)) {
  throw new UnauthorizedError();
}
```

---

## Performance Optimizations

### 1. Delta Encoding
```typescript
// Only send changed fields
{
  type: 'update',
  entityId: 'task_123',
  payload: { 
    status: 'done'  // Only this field changed
  }
}
```

### 2. Compression
```typescript
// Compress large payloads
if (operations.length > 10) {
  requestBody = gzip(JSON.stringify(operations));
  headers['Content-Encoding'] = 'gzip';
}
```

### 3. Parallel Processing
```typescript
// Process independent operations in parallel
const results = await Promise.all(
  operations.map(op => processOperation(op))
);
```

### 4. Incremental Sync Windows
```typescript
// Limit pull window to prevent overwhelming client
const MAX_PULL_WINDOW = 7 * 24 * 60 * 60 * 1000;  // 7 days

if (now() - lastSyncedAt > MAX_PULL_WINDOW) {
  // Recommend full sync
  return { recommendation: 'FULL_SYNC_REQUIRED' };
}
```

---

## Future Enhancements

### Phase 2 Features

1. **Real-Time Sync (WebSocket)**
   ```typescript
   ws.on('task-updated', (task) => {
     applyRemoteChange(task);
   });
   ```

2. **Operational Transform**
   - For collaborative editing
   - Better conflict resolution

3. **Sync Profiles**
   - Aggressive: Sync every 10s
   - Balanced: Sync every 30s
   - Conservative: Sync every 5min

4. **Selective Sync**
   ```typescript
   // Only sync specific tags
   pullRequest: {
     filters: {
       tags: ['Work', 'Urgent']
     }
   }
   ```

5. **Sync Analytics**
   - Track sync frequency
   - Measure conflict rate
   - Optimize sync timing

---

**Document Version:** 1.0  
**Last Updated:** January 6, 2026  
**Related Documents:**
- [Authentication Plan](./authentication-plan.md)
- [Tasks Endpoints Plan](./tasks-endpoints.md)
- [Tags Endpoints Plan](./tags-endpoints.md)
