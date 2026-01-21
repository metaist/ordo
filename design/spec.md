# ordo - Design Specification

## Overview

ordo is a just-in-time assistant that helps capture ideas and break them down into actionable tasks.

## Tiers

### Tier 1 (Current Focus)
- Capture ideas when they arise (mobile web)
- Break down ideas into plans and tasks
- Prioritize tasks

### Tier 2 (Future)
- Reminders at the right time and/or place
- Model energy, attention, and relationships; notice patterns
- Check in and hold accountable

### Tier 3 (Future)
- Background research and surfacing relevant information
- Divvy up work between human and agent based on fit and availability

### Tier 4 (Future)
- Participate in meetings: report progress, track commitments, surface references

---

## Data Model

### Ideas
Raw captures from the user. May be vague, incomplete, or compound.

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| text | string | The raw idea text |
| location_name | string? | Named location (e.g., "home", "office") |
| coords | string? | GPS coordinates "lat,lon" |
| status | enum | inbox, processed, archived |
| created_at | datetime | ISO8601 timestamp |

**Statuses:**
- `inbox` - Newly captured, awaiting AI processing
- `processed` - AI has generated tasks from this idea
- `archived` - No longer active (completed, abandoned, or merged)

### Tasks
Actionable items derived from ideas.

| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| text | string | Task description |
| source_idea_ids | int[] | Ideas this task came from |
| status | enum | proposed, accepted, done, rejected |
| order | int? | Position in active queue |
| dependencies | int[] | Task IDs that must complete first |
| created_at | datetime | ISO8601 timestamp |
| updated_at | datetime | ISO8601 timestamp |

**Statuses:**
- `proposed` - AI-generated, awaiting human review
- `accepted` - Human accepted, in active queue
- `done` - Completed
- `rejected` - Human rejected (won't do)

### Users
| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| email | string | Unique email |
| google_id | string? | Google OAuth ID |
| created_at | datetime | ISO8601 timestamp |

### API Tokens
| Field | Type | Description |
|-------|------|-------------|
| id | int | Primary key |
| user_id | int | Foreign key to users |
| token_hash | string | SHA256 hash of token |
| name | string | Human-readable name |
| created_at | datetime | ISO8601 timestamp |

---

## User Flows

### Capture Flow
1. User opens mobile web app
2. Types idea in text box
3. Browser captures GPS coordinates (if permitted)
4. User submits (button or Ctrl+Enter)
5. Idea saved with status=inbox
6. Confirmation shown, form cleared

### Processing Flow (Background)
1. Cron job runs every N minutes
2. Fetch all ideas with status=inbox
3. For each idea:
   - Send to LLM with context (existing accepted tasks)
   - LLM returns structured task breakdown
   - Create tasks with status=proposed
   - Update idea status=processed
4. Send push notification if tasks were created

### Review Flow
1. User opens /review page
2. Sees list of proposed tasks
3. For each task, can:
   - Accept (✓) - moves to active queue
   - Reject (✗) - marks as rejected
   - Edit - modify text (future)
4. Can send bulk instructions to AI for reprocessing

### Task Flow
1. User opens /tasks page
2. Sees accepted tasks ordered by priority
3. Can mark tasks as done
4. Completed tasks removed from view

---

## API Endpoints

### Ideas
- `POST /api/ideas` - Create idea
- `GET /api/ideas` - List ideas (filter by status)
- `GET /api/ideas/{id}` - Get idea (future)
- `PATCH /api/ideas/{id}` - Update idea (future)
- `DELETE /api/ideas/{id}` - Delete idea (future)

### Tasks
- `GET /api/tasks` - List tasks (filter by status)
- `GET /api/tasks/{id}` - Get task (future)
- `PATCH /api/tasks/{id}/accept` - Accept proposed task
- `PATCH /api/tasks/{id}/reject` - Reject proposed task
- `PATCH /api/tasks/{id}/done` - Mark task as done
- `PATCH /api/tasks/{id}` - Update task (future)
- `DELETE /api/tasks/{id}` - Delete task (future)
- `POST /api/tasks/instruct` - Send instruction for AI reprocessing

### Auth
- `GET /auth/login` - Redirect to Google OAuth
- `GET /auth/callback` - Handle OAuth callback
- `POST /auth/tokens` - Create new API token (authenticated)

---

## UI Pages

### / (Capture)
- Text area for idea input
- Location status indicator
- Submit button
- Recent ideas list (last 10)
  - Click to view/edit (future)
  - Swipe to delete (future)

### /review
- List of proposed tasks
- Accept/reject buttons per task
- Bulk instruction text box
- Empty state with link to capture

### /tasks
- List of accepted tasks
- Done button per task
- Task ordering (drag to reorder - future)
- Empty state with link to review

---

## Technical Stack

- **Backend**: Python, FastAPI, SQLite
- **Frontend**: Vanilla JS, minimal CSS
- **LLM**: BYOK (OpenRouter, Anthropic, OpenAI)
- **Auth**: Google OAuth, API tokens
- **Hosting**: GCP (user's existing box)
- **Notifications**: Web Push (VAPID)

---

## Open Questions

1. **Named locations**: How to resolve "home" to coordinates? Query recent coords? Explicit mapping?

2. **Task dependencies**: How to visualize? How to handle when dependency is rejected?

3. **Idea merging/splitting**: UI for combining related ideas or breaking apart compound ones?

4. **Priority algorithm**: How to order tasks? Manual? AI-suggested? Energy-based?

5. **Offline support**: PWA with local storage? Sync strategy?

---

## Future Considerations

- Multi-user support (already have user model)
- Sharing/collaboration on projects
- Calendar integration for time-based tasks
- Location-based reminders (geofencing)
- Voice input transcription
- Email/SMS capture
