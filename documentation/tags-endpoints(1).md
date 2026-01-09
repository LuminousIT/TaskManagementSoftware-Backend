# Tags API Endpoints Documentation

## Table of Contents
1. [Understanding Tags](#understanding-tags)
2. [Why Tag Colors Matter](#why-tag-colors-matter)
3. [Overview](#overview)
4. [Data Models](#data-models)
5. [Endpoints](#endpoints)
6. [Tag Usage & Statistics](#tag-usage--statistics)
7. [Error Handling](#error-handling)
8. [Validation](#validation)
9. [Database Schema](#database-schema)
10. [Testing](#testing)

---

## Understanding Tags

### What Are Tags?

**Tags are reusable labels that allow users to categorize and organize tasks across multiple dimensions.**

Unlike status (todo/in-progress/done) or priority (low/medium/high) which are single-valued, tags provide unlimited flexibility:

```typescript
// A task can only have ONE status and ONE priority
status: "in-progress"
priority: "high"

// But a task can have MANY tags for multi-dimensional organization
tags: ["Work", "Backend", "Bug", "Critical", "Sprint-5"]
```

### Why Tags Are Essential in Our System

#### 1. Multi-Dimensional Organization

**Problem:** Single-dimension categorization is limiting
```
Task: "Fix login bug"
Status: in-progress (only tells you progress)
Priority: high (only tells you urgency)
```

**Solution:** Tags provide context across multiple dimensions
```
Task: "Fix login bug"
Tags: [Work, Backend, Bug, Critical, Client-Facing]

Now you know:
- It's a work task (not personal)
- Backend-related (not frontend)
- It's a bug (not a feature)
- Critical severity
- Affects clients (not just internal)
```

#### 2. Flexible Personal Organization

Different users organize differently:

**Developer:**
```
Tags: ["Frontend", "Backend", "Bug", "Feature", "Tech-Debt", "Review"]
```

**Manager:**
```
Tags: ["Team-A", "Team-B", "Strategic", "Operational", "Q1-Goal"]
```

**Freelancer:**
```
Tags: ["Client: Acme", "Client: TechCorp", "Billable", "Internal"]
```

**Student:**
```
Tags: ["Math", "Physics", "Assignment", "Exam-Prep", "Group-Project"]
```

#### 3. Critical for Offline-First Architecture

**Efficient Synchronization:**

Without separate tag management, syncing 1000 tasks means duplicating tag data 1000 times:
```json
{
  "tasks": [
    { "id": "1", "tags": [{ "name": "Work", "color": "#3B82F6" }] },
    { "id": "2", "tags": [{ "name": "Work", "color": "#3B82F6" }] },
    // Tag data repeated 1000 times!
  ]
}
// Payload: ~500KB
```

With tag endpoints, sync tags once (2KB) and tasks reference them by ID (100KB):
```json
// Sync tags first
{ "tags": [{ "id": "tag1", "name": "Work", "color": "#3B82F6" }] }

// Then sync tasks with just IDs
{ "tasks": [
  { "id": "1", "tags": ["tag1"] },
  { "id": "2", "tags": ["tag1"] }
]}
// Total: ~102KB (80% reduction!)
```

**Conflict Resolution:**

When user edits tag color on two devices offline:
```
Device A: Changes "Work" to red
Device B: Changes "Work" to blue

With tag endpoints: 1 conflict to resolve
Without: Must resolve conflict in every task (potentially 100+ conflicts)
```

#### 4. Normalized State Management

Tags teach fundamental state management patterns:

**Bad (Denormalized):**
```typescript
// Tag data duplicated everywhere
tasks: [
  { id: "1", tags: [{ id: "tag1", name: "Work", color: "#3B82F6" }] },
  { id: "2", tags: [{ id: "tag1", name: "Work", color: "#3B82F6" }] }
]
// Update color: must update 100 places!
```

**Good (Normalized):**
```typescript
tags: { "tag1": { id: "tag1", name: "Work", color: "#3B82F6" } }
tasks: { "1": { id: "1", tagIds: ["tag1"] } }
// Update color: change once, all tasks see it instantly!
```

#### 5. Powerful Filtering Across Views

**List View:** Filter tasks by multiple tags
```http
GET /tasks?tags=Work,Backend,Bug
```

**Kanban Board:** Show only specific tagged items
```
Filter: [Backend] [Bug] → Shows only backend bugs across all columns
```

**Calendar View:** Color-code events by tags
```
Blue dots = Work
Red dots = Urgent
Green dots = Personal
```

---

## Why Tag Colors Matter

### Visual Recognition Speed

**Human brain processes colors 3-4x faster than text:**
- Color recognition: ~150ms (visual cortex)
- Text reading: ~500ms (language processing)

**Practical impact:** Finding all "Work" tasks in a 100-item list:
- With colors: ~2 seconds (scan for blue)
- Without colors: ~15 seconds (read each tag)

### The Problem Without Colors

Imagine scanning this list:
```
☐ Fix login bug        [Work] [Backend] [Bug]
☐ Design homepage      [Work] [Frontend] [Design]
☐ Review PR #123       [Work] [Backend] [Review]
☐ Grocery shopping     [Personal] [Errands]
☐ Pay bills           [Personal] [Finance]
☐ Call dentist        [Personal] [Health]
☐ Update docs         [Work] [Documentation]
☐ Plan vacation       [Personal] [Travel]
☐ Team meeting        [Work] [Meeting]
☐ Fix CSS bug         [Work] [Frontend] [Bug]
```
**All tags look the same - must read every tag to find patterns.**

### The Solution With Colors

```
☐ Fix login bug        🔵Work 🟢Backend 🔴Bug
☐ Design homepage      🔵Work 🟣Frontend 🟡Design
☐ Review PR #123       🔵Work 🟢Backend 🟠Review
☐ Grocery shopping     🔷Personal ⚪Errands
☐ Pay bills           🔷Personal 💚Finance
☐ Call dentist        🔷Personal 💙Health
☐ Update docs         🔵Work 📘Documentation
☐ Plan vacation       🔷Personal ✈️Travel
☐ Team meeting        🔵Work 🗓️Meeting
☐ Fix CSS bug         🔵Work 🟣Frontend 🔴Bug
```
**Instant pattern recognition:**
- Blue = Work (5 tasks)
- Light blue = Personal (5 tasks)
- Red = Bugs (2 urgent items)

### Critical for Calendar View

Without colors, calendar view is nearly useless:
```
        January 2026
┌─────────────────────────────────┐
│ Mon  Tue  Wed  Thu  Fri  Sat Sun│
│  6    7    8    9   10   11  12 │
│ •    •    •    •   •         │  All dots look
│ •         •    •   •         │  the same!
│ •         •                  │
```

With colors, you see patterns instantly:
```
        January 2026
┌─────────────────────────────────┐
│ Mon  Tue  Wed  Thu  Fri  Sat Sun│
│  6    7    8    9   10   11  12 │
│ 🔵   🟢   🔵   🟣  🔴        │  Blue = Work
│ 🟣        🔵   🔵  🔵        │  Red = Urgent
│ 🔴        🟢                 │  Green = Backend
│                              │  Purple = Frontend
│ "Heavy work week!"            │
│ "Thursday is backend-focused"  │
│ "Friday has urgent deadline!"  │
```

### Color as Information Layer

Users naturally assign meaning to colors:

**Priority-based:**
```typescript
{ name: "Critical", color: "#EF4444" }  // Red - urgent!
{ name: "High", color: "#F97316" }      // Orange
{ name: "Medium", color: "#EAB308" }    // Yellow
{ name: "Low", color: "#10B981" }       // Green
```

**Category-based:**
```typescript
{ name: "Work", color: "#3B82F6" }      // Blue - professional
{ name: "Personal", color: "#8B5CF6" }  // Purple
{ name: "Health", color: "#10B981" }    // Green - wellness
{ name: "Finance", color: "#14B8A6" }   // Teal - money
```

### Cognitive Load Reduction

**With colors, your brain filters visually before reading:**
1. Eyes scan for color patterns (subconscious)
2. Brain identifies relevant items (fast)
3. Read text only for selected items (efficient)

**Without colors, you must:**
1. Read every tag on every task (slow)
2. Process text for each tag (mental effort)
3. Build mental model of categories (exhausting)

### Consistency Across Views

Colors provide visual continuity:
```
List View:          Kanban View:        Calendar View:
🔵 Work       →     Card with 🔵    →   Day with 🔵
🟢 Backend    →     Card with 🔵🟢  →   Day with 🔵🟢
🔴 Bug        →     Card with 🔵🟢🔴 →  Day with 🔵🟢🔴
```
**Same task, same colors, everywhere. Mental model stays consistent.**

### Industry Standard

Every major task management app uses tag colors:
- **Todoist:** Color-coded labels
- **Asana:** Colored tags  
- **Trello:** Colored labels
- **Notion:** Colored tags
- **Things:** Colored tags

Users expect this feature - it's table stakes.

### Implementation Cost vs Value

**Cost (Minimal):**
- One `VARCHAR(7)` field for hex color
- Simple regex validation: `/^#[0-9A-Fa-f]{6}$/`
- Default value: `'#6B7280'`

**Value (Significant):**
- Much better UX and scanability
- Essential for calendar view usability
- Reduces cognitive load
- Professional polish
- Competitive feature parity

**Verdict:** The 7-byte storage cost per tag is worth the massive UX improvement.

---

## Overview

### Base URL
```
/api/v1/tags
```

### Authentication
All endpoints require Bearer token:
```http
Authorization: Bearer <access_token>
```

### Key Features
- CRUD operations for tags
- Tag color customization
- Tag usage statistics
- Automatic task association management
- Prevent deletion of tags in use (with override option)
- Case-insensitive duplicate prevention
- Bulk operations

---

## Data Models

### Tag

```typescript
interface Tag {
  id: string;                    // UUID
  userId: string;                // Owner
  name: string;                  // 1-50 chars, unique per user
  color: string;                 // Hex color code (e.g., "#3B82F6")
  createdAt: string;             // ISO timestamp
  updatedAt: string;             // ISO timestamp
  taskCount?: number;            // Number of tasks using this tag (optional)
}
```

### Request/Response Models

```typescript
// Create
interface CreateTagRequest {
  name: string;                  // Required, 1-50 chars
  color?: string;                // Optional, defaults to "#6B7280"
}

// Update
interface UpdateTagRequest {
  name?: string;                 // Optional, 1-50 chars
  color?: string;                // Optional, hex color
}

// List Response
interface GetTagsResponse {
  tags: Tag[];
  total: number;
}

// Tag with Statistics
interface TagWithStats extends Tag {
  taskCount: number;             // Total tasks with this tag
  tasksByStatus: {
    todo: number;
    'in-progress': number;
    done: number;
  };
  lastUsed: string | null;       // When last assigned to a task
}

// Bulk Create
interface BulkCreateTagsRequest {
  tags: Array<{
    name: string;
    color?: string;
    tempId?: string;             // For client mapping
  }>;
}

interface BulkCreateTagsResponse {
  created: Array<{
    tag: Tag;
    tempId?: string;
  }>;
  failed: Array<{
    name: string;
    tempId?: string;
    error: string;
  }>;
  summary: {
    total: number;
    succeeded: number;
    failed: number;
  };
}
```

---

## Endpoints

### 1. GET /tags

**Purpose:** List all tags for the authenticated user.

**Query Parameters:**
```typescript
interface GetTagsQuery {
  includeStats?: boolean;        // Include usage statistics (default: false)
  sortBy?: 'name' | 'createdAt' | 'taskCount';  // Default: 'name'
  sortOrder?: 'asc' | 'desc';    // Default: 'asc'
  search?: string;               // Search tag names
  unused?: boolean;              // Filter tags with no tasks
}
```

**Examples:**
```http
GET /tags
GET /tags?includeStats=true
GET /tags?sortBy=taskCount&sortOrder=desc
GET /tags?search=work
GET /tags?unused=true
```

**Response (200):**
```json
{
  "tags": [
    {
      "id": "tag_550e8400-e29b-41d4-a716-446655440000",
      "userId": "user_123",
      "name": "Work",
      "color": "#3B82F6",
      "createdAt": "2026-01-01T10:00:00Z",
      "updatedAt": "2026-01-01T10:00:00Z",
      "taskCount": 15
    },
    {
      "id": "tag_660f9511-f30c-52e5-b827-557766551111",
      "userId": "user_123",
      "name": "Personal",
      "color": "#10B981",
      "createdAt": "2026-01-02T14:30:00Z",
      "updatedAt": "2026-01-02T14:30:00Z",
      "taskCount": 8
    }
  ],
  "total": 2
}
```

**Response with Statistics (200):**
```json
{
  "tags": [
    {
      "id": "tag_550e8400-e29b-41d4-a716-446655440000",
      "userId": "user_123",
      "name": "Work",
      "color": "#3B82F6",
      "createdAt": "2026-01-01T10:00:00Z",
      "updatedAt": "2026-01-01T10:00:00Z",
      "taskCount": 15,
      "tasksByStatus": {
        "todo": 5,
        "in-progress": 8,
        "done": 2
      },
      "lastUsed": "2026-01-06T09:30:00Z"
    }
  ],
  "total": 1
}
```

**Errors:**
- 401: Unauthorized

---

### 2. GET /tags/:id

**Purpose:** Get single tag by ID with optional statistics.

**Path:** `/tags/{uuid}`

**Query Parameters:**
```typescript
interface GetTagQuery {
  includeStats?: boolean;        // Include usage statistics
  includeTasks?: boolean;        // Include list of tasks using this tag
}
```

**Examples:**
```http
GET /tags/tag_550e8400-e29b-41d4-a716-446655440000
GET /tags/tag_550e8400-e29b-41d4-a716-446655440000?includeStats=true
GET /tags/tag_550e8400-e29b-41d4-a716-446655440000?includeTasks=true
```

**Response (200):**
```json
{
  "tag": {
    "id": "tag_550e8400-e29b-41d4-a716-446655440000",
    "userId": "user_123",
    "name": "Work",
    "color": "#3B82F6",
    "createdAt": "2026-01-01T10:00:00Z",
    "updatedAt": "2026-01-01T10:00:00Z"
  }
}
```

**Response with Tasks (200):**
```json
{
  "tag": {
    "id": "tag_550e8400-e29b-41d4-a716-446655440000",
    "userId": "user_123",
    "name": "Work",
    "color": "#3B82F6",
    "createdAt": "2026-01-01T10:00:00Z",
    "updatedAt": "2026-01-01T10:00:00Z",
    "taskCount": 15
  },
  "tasks": [
    {
      "id": "task_abc",
      "title": "Complete project proposal",
      "status": "in-progress"
    }
    // ... more tasks
  ]
}
```

**Errors:**
- 404: Tag not found
- 403: Not authorized to view this tag

---

### 3. POST /tags

**Purpose:** Create a new tag.

**Request Body:**
```json
{
  "name": "Urgent",
  "color": "#EF4444"
}
```

**Validation:**
- `name`: Required, 1-50 chars, unique per user (case-insensitive)
- `color`: Optional, valid hex color, defaults to "#6B7280"

**Response (201):**
```json
{
  "tag": {
    "id": "tag_770g0622-g41d-63f6-c938-668877662222",
    "userId": "user_123",
    "name": "Urgent",
    "color": "#EF4444",
    "createdAt": "2026-01-06T12:00:00Z",
    "updatedAt": "2026-01-06T12:00:00Z",
    "taskCount": 0
  }
}
```

**Errors:**
- 400: Validation error (invalid name, invalid color)
- 409: Tag with this name already exists

**Error Example:**
```json
{
  "error": "TAG_ALREADY_EXISTS",
  "message": "A tag with the name 'Urgent' already exists",
  "existingTag": {
    "id": "tag_xyz",
    "name": "Urgent",
    "color": "#EF4444"
  }
}
```

---

### 4. PUT /tags/:id

**Purpose:** Update a tag (name and/or color).

**Path:** `/tags/{uuid}`

**Request Body:**
```json
{
  "name": "Work Projects",
  "color": "#2563EB"
}
```

**Response (200):**
```json
{
  "tag": {
    "id": "tag_550e8400-e29b-41d4-a716-446655440000",
    "userId": "user_123",
    "name": "Work Projects",
    "color": "#2563EB",
    "createdAt": "2026-01-01T10:00:00Z",
    "updatedAt": "2026-01-06T12:30:00Z",
    "taskCount": 15
  }
}
```

**Errors:**
- 404: Tag not found
- 400: Validation error
- 409: Tag name already exists (different tag)

---

### 5. PATCH /tags/:id

**Purpose:** Partially update a tag (only specified fields).

**Path:** `/tags/{uuid}`

**Request Body:**
```json
{
  "color": "#8B5CF6"
}
```

**Response (200):**
```json
{
  "tag": {
    "id": "tag_550e8400-e29b-41d4-a716-446655440000",
    "userId": "user_123",
    "name": "Work",
    "color": "#8B5CF6",
    "createdAt": "2026-01-01T10:00:00Z",
    "updatedAt": "2026-01-06T12:45:00Z",
    "taskCount": 15
  }
}
```

**Errors:**
- 404: Tag not found
- 400: Validation error
- 409: Tag name already exists (if name provided)

---

### 6. DELETE /tags/:id

**Purpose:** Delete a tag.

**Path:** `/tags/{uuid}`

**Query Parameters:**
```typescript
interface DeleteTagQuery {
  force?: boolean;               // Force delete even if used in tasks (default: false)
  removeFromTasks?: boolean;     // If force=true, remove from tasks (default: true)
}
```

**Behavior:**
- **Default** (`force=false`): Fails if tag is used in any tasks
- **Force** (`force=true`): Deletes tag and optionally removes from tasks

**Examples:**
```http
DELETE /tags/tag_550e8400-e29b-41d4-a716-446655440000
DELETE /tags/tag_550e8400-e29b-41d4-a716-446655440000?force=true
DELETE /tags/tag_550e8400-e29b-41d4-a716-446655440000?force=true&removeFromTasks=false
```

**Response (200) - Unused Tag:**
```json
{
  "success": true,
  "deletedAt": "2026-01-06T13:00:00Z",
  "message": "Tag deleted successfully"
}
```

**Response (200) - Force Delete:**
```json
{
  "success": true,
  "deletedAt": "2026-01-06T13:00:00Z",
  "message": "Tag deleted and removed from 15 tasks"
}
```

**Error (409) - Tag In Use:**
```json
{
  "error": "TAG_IN_USE",
  "message": "Cannot delete tag that is being used by tasks",
  "taskCount": 15,
  "hint": "Use force=true to delete anyway or remove tag from tasks first"
}
```

**Errors:**
- 404: Tag not found
- 409: Tag in use (when force=false)

---

### 7. POST /tags/bulk

**Purpose:** Create multiple tags at once.

**Request Body:**
```json
{
  "tags": [
    {
      "name": "Frontend",
      "color": "#3B82F6",
      "tempId": "temp_1"
    },
    {
      "name": "Backend",
      "color": "#10B981",
      "tempId": "temp_2"
    },
    {
      "name": "Design",
      "tempId": "temp_3"
    }
  ]
}
```

**Response (200):**
```json
{
  "created": [
    {
      "tag": {
        "id": "tag_abc123",
        "name": "Frontend",
        "color": "#3B82F6",
        "createdAt": "2026-01-06T13:00:00Z",
        "updatedAt": "2026-01-06T13:00:00Z",
        "taskCount": 0
      },
      "tempId": "temp_1"
    },
    {
      "tag": {
        "id": "tag_def456",
        "name": "Backend",
        "color": "#10B981",
        "createdAt": "2026-01-06T13:00:00Z",
        "updatedAt": "2026-01-06T13:00:00Z",
        "taskCount": 0
      },
      "tempId": "temp_2"
    }
  ],
  "failed": [
    {
      "name": "Design",
      "tempId": "temp_3",
      "error": "Tag with name 'Design' already exists"
    }
  ],
  "summary": {
    "total": 3,
    "succeeded": 2,
    "failed": 1
  }
}
```

**Limits:**
- Max 50 tags per request

**Errors:**
- 400: Validation error
- 413: Too many tags (>50)

---

### 8. GET /tags/stats

**Purpose:** Get aggregate statistics about all tags.

**Response (200):**
```json
{
  "totalTags": 12,
  "tagsInUse": 8,
  "unusedTags": 4,
  "totalTasksTagged": 145,
  "averageTasksPerTag": 12.08,
  "mostUsedTags": [
    {
      "id": "tag_abc",
      "name": "Work",
      "taskCount": 45,
      "color": "#3B82F6"
    },
    {
      "id": "tag_def",
      "name": "Personal",
      "taskCount": 32,
      "color": "#10B981"
    }
  ],
  "recentlyCreated": [
    {
      "id": "tag_ghi",
      "name": "Urgent",
      "createdAt": "2026-01-06T10:00:00Z",
      "color": "#EF4444"
    }
  ],
  "colorDistribution": {
    "#3B82F6": 3,
    "#10B981": 2,
    "#EF4444": 1
  }
}
```

---

### 9. POST /tags/merge

**Purpose:** Merge multiple tags into one (combines all task associations).

**Request Body:**
```json
{
  "sourceTagIds": [
    "tag_abc123",
    "tag_def456"
  ],
  "targetTagId": "tag_ghi789",
  "deleteSourceTags": true
}
```

**Behavior:**
1. Move all tasks from source tags to target tag
2. Optionally delete source tags after merge
3. Remove duplicate associations

**Response (200):**
```json
{
  "success": true,
  "targetTag": {
    "id": "tag_ghi789",
    "name": "Work",
    "taskCount": 35
  },
  "tasksAffected": 35,
  "sourceTagsDeleted": 2,
  "message": "Successfully merged 2 tags into 'Work'"
}
```

**Errors:**
- 404: One or more tags not found
- 400: Cannot merge tag into itself
- 400: Source and target must be different

---

## Tag Usage & Statistics

### Task Count

Each tag includes a `taskCount` field indicating how many tasks currently use that tag.

**Calculation:**
```sql
SELECT 
  t.id,
  t.name,
  t.color,
  COUNT(tt.task_id) as task_count
FROM tags t
LEFT JOIN task_tags tt ON t.id = tt.tag_id
LEFT JOIN tasks task ON tt.task_id = task.id AND task.is_deleted = false
WHERE t.user_id = ?
GROUP BY t.id;
```

### Usage by Status

When `includeStats=true`, get breakdown by task status:

```typescript
interface TasksByStatus {
  todo: number;
  'in-progress': number;
  done: number;
}
```

### Last Used

Track when a tag was last assigned to a task:

```sql
SELECT MAX(task.updated_at) as last_used
FROM task_tags tt
JOIN tasks task ON tt.task_id = task.id
WHERE tt.tag_id = ? AND task.is_deleted = false;
```

---

## Error Handling

### Standard Error Format

```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable message",
  "details": {},
  "timestamp": "2026-01-06T12:00:00Z",
  "path": "/api/v1/tags"
}
```

### Error Codes

| Status | Error Code | Description |
|--------|------------|-------------|
| 400 | VALIDATION_ERROR | Invalid input data |
| 400 | INVALID_COLOR | Invalid hex color format |
| 401 | UNAUTHORIZED | Missing/invalid token |
| 403 | FORBIDDEN | No access to resource |
| 404 | TAG_NOT_FOUND | Tag doesn't exist |
| 409 | TAG_ALREADY_EXISTS | Duplicate tag name |
| 409 | TAG_IN_USE | Cannot delete tag in use |
| 413 | PAYLOAD_TOO_LARGE | Too many tags in bulk request |
| 429 | RATE_LIMIT_EXCEEDED | Too many requests |

### Validation Error Example

```json
{
  "error": "VALIDATION_ERROR",
  "message": "Invalid tag data",
  "fields": {
    "name": ["Name is required", "Name must be 1-50 characters"],
    "color": ["Invalid hex color format. Use #RRGGBB"]
  }
}
```

### Duplicate Tag Error

```json
{
  "error": "TAG_ALREADY_EXISTS",
  "message": "A tag with this name already exists (case-insensitive)",
  "existingTag": {
    "id": "tag_abc123",
    "name": "Work",
    "color": "#3B82F6"
  },
  "hint": "Tag names are case-insensitive. 'Work', 'work', and 'WORK' are considered duplicates"
}
```

### Tag In Use Error

```json
{
  "error": "TAG_IN_USE",
  "message": "Cannot delete tag that is being used by tasks",
  "taskCount": 15,
  "tasks": [
    {
      "id": "task_123",
      "title": "Complete documentation"
    }
  ],
  "hint": "Use force=true to delete anyway, or remove tag from tasks first"
}
```

---

## Validation

### Tag Field Rules

```typescript
const tagValidation = {
  name: {
    required: true,
    minLength: 1,
    maxLength: 50,
    trim: true,
    notOnlyWhitespace: true,
    caseInsensitiveUnique: true  // Per user
  },
  color: {
    required: false,
    format: /^#[0-9A-Fa-f]{6}$/,  // #RRGGBB
    default: '#6B7280',
    normalize: (color) => color.toUpperCase()
  }
};
```

### Color Validation

**Valid formats:**
```
#3B82F6  ✅
#FFFFFF  ✅
#000000  ✅
```

**Invalid formats:**
```
3B82F6   ❌ (missing #)
#3B82F   ❌ (too short)
#3B82F6F ❌ (too long)
rgb(...)  ❌ (not hex)
blue     ❌ (not hex)
```

### Name Validation

**Valid names:**
```
Work           ✅
Personal       ✅
Q1 2026        ✅
🔥 Urgent      ✅ (emojis allowed)
Client: Acme   ✅
```

**Invalid names:**
```
                ❌ (empty)
   (spaces)     ❌ (only whitespace)
(51+ chars)     ❌ (too long)
```

**Duplicate Detection (Case-Insensitive):**
```
Existing: "Work"
New: "work"      ❌ Duplicate
New: "WORK"      ❌ Duplicate
New: "Work!"     ✅ Different
```

### Error Messages

```typescript
const validationMessages = {
  name: {
    required: 'Tag name is required',
    minLength: 'Tag name cannot be empty',
    maxLength: 'Tag name must be 50 characters or less',
    notEmpty: 'Tag name cannot be only whitespace',
    duplicate: 'A tag with this name already exists (case-insensitive)'
  },
  color: {
    invalid: 'Color must be a valid hex color (e.g., #3B82F6)',
    format: 'Color format must be #RRGGBB'
  }
};
```

---

## Database Schema

### Tags Table

```sql
CREATE TABLE tags (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name VARCHAR(50) NOT NULL,
  color VARCHAR(7) NOT NULL DEFAULT '#6B7280',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  -- Constraints
  CONSTRAINT tag_name_not_empty CHECK (LENGTH(TRIM(name)) > 0),
  CONSTRAINT valid_hex_color CHECK (color ~ '^#[0-9A-Fa-f]{6}$'),
  
  -- Case-insensitive unique constraint per user
  UNIQUE (user_id, LOWER(name))
);

-- Indexes
CREATE INDEX idx_tags_user_id ON tags(user_id);
CREATE INDEX idx_tags_name ON tags(LOWER(name));
CREATE INDEX idx_tags_created_at ON tags(created_at DESC);

-- Auto-update timestamp trigger
CREATE TRIGGER update_tags_timestamp
  BEFORE UPDATE ON tags
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at();
```

### Task-Tags Junction Table

```sql
CREATE TABLE task_tags (
  task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  tag_id UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  PRIMARY KEY (task_id, tag_id)
);

-- Indexes for performance
CREATE INDEX idx_task_tags_task_id ON task_tags(task_id);
CREATE INDEX idx_task_tags_tag_id ON task_tags(tag_id);
CREATE INDEX idx_task_tags_created_at ON task_tags(created_at DESC);
```

### Views for Statistics

```sql
-- Tag usage statistics view
CREATE VIEW tag_stats AS
SELECT 
  t.id,
  t.user_id,
  t.name,
  t.color,
  COUNT(DISTINCT tt.task_id) as task_count,
  COUNT(DISTINCT CASE WHEN task.status = 'todo' THEN tt.task_id END) as todo_count,
  COUNT(DISTINCT CASE WHEN task.status = 'in-progress' THEN tt.task_id END) as in_progress_count,
  COUNT(DISTINCT CASE WHEN task.status = 'done' THEN tt.task_id END) as done_count,
  MAX(task.updated_at) as last_used
FROM tags t
LEFT JOIN task_tags tt ON t.id = tt.tag_id
LEFT JOIN tasks task ON tt.task_id = task.id AND task.is_deleted = false
GROUP BY t.id, t.user_id, t.name, t.color;
```

---

## Testing

### Unit Tests

**Validation:**
- ✅ Valid tag data passes
- ✅ Missing name rejected
- ✅ Empty name rejected
- ✅ Name > 50 chars rejected
- ✅ Invalid color format rejected
- ✅ Valid hex colors accepted (#3B82F6, #FFFFFF, #000000)

**Business Logic:**
- ✅ Default color applied
- ✅ Color normalized to uppercase
- ✅ Name trimmed
- ✅ Case-insensitive duplicate detection

### Integration Tests

**CRUD:**
- ✅ Create tag → 201 with tag
- ✅ Create duplicate name → 409
- ✅ Create with same name different case → 409
- ✅ Get all tags → Returns user's tags only
- ✅ Get tag by ID → 200 with tag
- ✅ Get non-existent tag → 404
- ✅ Update tag name → 200 with updated tag
- ✅ Update to duplicate name → 409
- ✅ Update color → 200 with updated tag
- ✅ Delete unused tag → 200 success
- ✅ Delete tag in use → 409
- ✅ Delete with force=true → 200, removes from tasks

**Statistics:**
- ✅ taskCount accurate
- ✅ tasksByStatus accurate
- ✅ lastUsed timestamp correct
- ✅ Unused tags show count=0

**Bulk Operations:**
- ✅ Bulk create multiple tags
- ✅ Partial success on duplicates
- ✅ TempId mapping works

**Tag Merge:**
- ✅ Merge combines task associations
- ✅ Duplicate associations removed
- ✅ Source tags deleted if requested
- ✅ Target tag count updated

**Authorization:**
- ✅ User sees only own tags
- ✅ Cannot access other user's tags
- ✅ Cannot update other user's tags

**Task Association:**
- ✅ Add tag to task
- ✅ Remove tag from task
- ✅ Task deletion cleans up associations
- ✅ Tag deletion (forced) removes from tasks

### Performance Tests

- ✅ List 100+ tags < 100ms
- ✅ Tag stats calculation < 200ms
- ✅ Bulk create 50 tags < 2s
- ✅ Tag merge with 1000+ tasks < 3s

### Edge Cases

- ✅ Tag name with emojis → Accepted
- ✅ Tag name with special chars → Accepted
- ✅ Very long color code → Rejected
- ✅ Uppercase vs lowercase names → Duplicate detected
- ✅ Leading/trailing spaces → Trimmed automatically
- ✅ Delete tag while tasks being created → Handled gracefully
- ✅ Update tag name to existing → 409 with details

---

## Rate Limiting

```typescript
const rateLimits = {
  'GET /tags': { limit: 100, window: 60 },
  'GET /tags/:id': { limit: 200, window: 60 },
  'POST /tags': { limit: 50, window: 60 },
  'PUT /tags/:id': { limit: 100, window: 60 },
  'PATCH /tags/:id': { limit: 100, window: 60 },
  'DELETE /tags/:id': { limit: 50, window: 60 },
  'POST /tags/bulk': { limit: 20, window: 60 },
  'GET /tags/stats': { limit: 50, window: 60 },
  'POST /tags/merge': { limit: 10, window: 60 }
};
```

---

## Security Considerations

### Authorization
- User can only access their own tags
- Verify ownership on all operations
- Tag associations only for user's tasks

### Input Validation
- Strict name length limits
- Hex color format validation
- SQL injection prevention (parameterized queries)
- XSS prevention (escape output if rendering)

### Data Integrity
- Case-insensitive uniqueness enforced
- Cascade delete on user deletion
- Junction table cleanup on tag/task deletion
- Transaction support for merge operations

---

## Common Use Cases

### 1. Quick Tag Creation
```typescript
// User types "Work" in task form
// If tag doesn't exist, create it with default color
const tag = await tagAPI.createTag({ name: "Work" });
```

### 2. Tag Autocomplete
```typescript
// Search tags as user types
const { tags } = await tagAPI.getTags({ search: "wor" });
// Returns: ["Work", "Workout", "Workshop"]
```

### 3. Tag Management View
```typescript
// Show all tags with usage stats
const { tags } = await tagAPI.getTags({ 
  includeStats: true,
  sortBy: 'taskCount',
  sortOrder: 'desc'
});
```

### 4. Cleanup Unused Tags
```typescript
// Find and delete unused tags
const { tags } = await tagAPI.getTags({ unused: true });
for (const tag of tags) {
  await tagAPI.deleteTag(tag.id);
}
```

### 5. Consolidate Similar Tags
```typescript
// Merge "Work" and "work-related" into "Work"
await tagAPI.mergeTags({
  sourceTagIds: ["tag_work_related"],
  targetTagId: "tag_work",
  deleteSourceTags: true
});
```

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

export const tagAPI = {
  // Get all tags
  getTags: (params?: GetTagsQuery) => 
    api.get<GetTagsResponse>('/tags', { params }),
  
  // Get single tag
  getTag: (id: string, params?: GetTagQuery) => 
    api.get<{ tag: Tag }>(`/tags/${id}`, { params }),
  
  // Create tag
  createTag: (data: CreateTagRequest) => 
    api.post<{ tag: Tag }>('/tags', data),
  
  // Update tag
  updateTag: (id: string, data: UpdateTagRequest) => 
    api.put<{ tag: Tag }>(`/tags/${id}`, data),
  
  // Partial update
  patchTag: (id: string, data: Partial<UpdateTagRequest>) => 
    api.patch<{ tag: Tag }>(`/tags/${id}`, data),
  
  // Delete tag
  deleteTag: (id: string, force = false, removeFromTasks = true) => 
    api.delete(`/tags/${id}`, { 
      params: { force, removeFromTasks } 
    }),
  
  // Bulk create
  bulkCreateTags: (data: BulkCreateTagsRequest) => 
    api.post<BulkCreateTagsResponse>('/tags/bulk', data),
  
  // Get statistics
  getStats: () => 
    api.get('/tags/stats'),
  
  // Merge tags
  mergeTags: (data: MergeTagsRequest) => 
    api.post('/tags/merge', data),
};
```

---

## React Hook Example

```typescript
import { create } from 'zustand';
import { tagAPI } from './api';

interface TagStore {
  tags: Tag[];
  isLoading: boolean;
  error: string | null;
  
  // Actions
  fetchTags: () => Promise<void>;
  createTag: (data: CreateTagRequest) => Promise<Tag>;
  updateTag: (id: string, data: UpdateTagRequest) => Promise<Tag>;
  deleteTag: (id: string, force?: boolean) => Promise<void>;
  
  // Helpers
  getTagByName: (name: string) => Tag | undefined;
  getOrCreateTag: (name: string, color?: string) => Promise<Tag>;
}

export const useTagStore = create<TagStore>((set, get) => ({
  tags: [],
  isLoading: false,
  error: null,
  
  fetchTags: async () => {
    set({ isLoading: true, error: null });
    try {
      const { data } = await tagAPI.getTags({ includeStats: true });
      set({ tags: data.tags, isLoading: false });
    } catch (error) {
      set({ error: error.message, isLoading: false });
    }
  },
  
  createTag: async (data) => {
    const { data: response } = await tagAPI.createTag(data);
    set(state => ({ tags: [...state.tags, response.tag] }));
    return response.tag;
  },
  
  updateTag: async (id, data) => {
    const { data: response } = await tagAPI.updateTag(id, data);
    set(state => ({
      tags: state.tags.map(t => t.id === id ? response.tag : t)
    }));
    return response.tag;
  },
  
  deleteTag: async (id, force = false) => {
    await tagAPI.deleteTag(id, force);
    set(state => ({
      tags: state.tags.filter(t => t.id !== id)
    }));
  },
  
  getTagByName: (name) => {
    return get().tags.find(
      t => t.name.toLowerCase() === name.toLowerCase()
    );
  },
  
  getOrCreateTag: async (name, color) => {
    const existing = get().getTagByName(name);
    if (existing) return existing;
    
    return get().createTag({ name, color });
  },
}));
```

---

## Best Practices

### 1. Tag Creation
- Create tags on-demand when user types new tag names
- Use default colors initially, allow customization later
- Trim and normalize names automatically

### 2. Tag Display
- Show task count to help users understand usage
- Sort by usage frequency by default
- Color-code tags consistently across views

### 3. Tag Deletion
- Warn users before deleting tags with tasks
- Offer to remove from tasks or cancel
- Show which tasks will be affected

### 4. Tag Organization
- Suggest merging similar tags (fuzzy matching)
- Identify and offer to delete unused tags
- Limit total tags per user (e.g., 100) to prevent clutter

### 5. Performance
- Cache tag list locally (changes infrequently)
- Lazy load tag statistics
- Use optimistic updates for better UX

---

## Future Enhancements

### Planned Features (Phase 2)

1. **Tag Hierarchies**
   - Parent/child tag relationships
   - Nested organization

2. **Tag Groups**
   - Organize tags into categories
   - E.g., "Projects", "Priorities", "Contexts"

3. **Smart Tags**
   - Auto-tag based on rules
   - E.g., "Overdue" tag applied automatically

4. **Tag Sharing**
   - Share tag definitions across users
   - Team-wide tag consistency

5. **Tag Analytics**
   - Tag usage over time
   - Productivity by tag
   - Tag correlation analysis

6. **Custom Tag Icons**
   - Icons in addition to colors
   - Better visual distinction

7. **Tag Templates**
   - Predefined tag sets
   - Quick setup for new users

---

**Document Version:** 1.0  
**Last Updated:** January 6, 2026  
**Related Documents:**
- [Authentication Plan](./authentication-plan.md)
- [Tasks Endpoints Plan](./tasks-endpoints.md)
- [Sync Endpoints Plan](./sync-endpoints.md) (Coming next)
