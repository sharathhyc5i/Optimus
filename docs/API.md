# API

Base path: `/api/v1`. All endpoints except `/health`, `/ready` and `/metrics` require authentication (bearer token from the auth provider). Request bodies are limited to 64KB unless noted. Errors use RFC 9457 problem details (`application/problem+json`).

Changing the SSE event contract or the response shapes below requires an ADR and an update to this file in the same PR (see CLAUDE.md).

## 1. Conventions

- **Auth:** `Authorization: Bearer <token>`. Tokens are validated on every request.
- **Request ID:** every response carries `X-Request-ID`. Clients may send one; the server generates one otherwise.
- **Rate limits:** per user and per IP (Redis token bucket). Responses include `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`. Exceeded limits return `429` with `Retry-After`.
- **Pagination:** cursor-based. `?limit=` (default 20, max 100) and `?cursor=`. Responses include `next_cursor`.
- **Timestamps:** RFC 3339 UTC.
- **IDs:** UUIDv7 strings.
- **CORS:** allow-list from `CORS_ALLOWED_ORIGINS`.

### 1.1 Error shape

```json
{
  "type": "https://optimus.app/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Try again in 12 seconds.",
  "request_id": "0190f2c4-..."
}
```

## 2. Auth (Phase 2)

### `POST /api/v1/auth/dev-session`

Creates an anonymous local user and returns a bearer token. Only available when `AUTH_DEV_SESSION_ENABLED=true`; otherwise `404`. Refused in production by config validation.

Response: `{ "access_token", "token_type": "bearer", "expires_in", "user_id" }`.

### `GET /api/v1/me`

Returns `{ "id" }` for the bearer token's user.

Tokens are HS256 JWTs with `sub`, `aud` and `exp`. The signing secret is `AUTH_SECRET`. In production, set it to the Supabase JWT secret so tokens issued by Supabase Auth are accepted.

## 3. Chat

### `POST /api/v1/chat/stream`

Starts or continues a conversation and streams the reply over Server-Sent Events.

Request:

```json
{
  "conversation_id": "0190f2c4-1111-7000-8000-000000000001",
  "message": "Can you remind me to call Amma on Friday?",
  "input_source": "text",
  "mode": "assistant"
}
```

- `conversation_id` is optional. Omit it to start a new conversation.
- `input_source` is `text` or `voice`.
- `mode` is optional. If omitted, the user's preference is used.
- Max `message` length: 8,000 characters.

Response: `text/event-stream`. See section 4 for the event contract.

Status codes: `200` stream started (errors after start arrive as `error` events), `400` invalid body, `401` unauthenticated, `413` body too large, `429` rate limited.

## 4. SSE event contract

Each event has a name (`event:`) and a JSON `data:` payload. Every payload includes `turn_id` and `seq` (monotonically increasing per turn, for reconnect and ordering).

**Implemented so far:** `orb_state`, `token`, `done`, `error`. The other events in the table are reserved and arrive in the phase that builds them (`memory_*` in Phase 3, `tool_*` and `emotion` in Phases 3 and 6). Clients ignore unknown event names.

Error codes emitted on `error`: `all-providers-failed` (retryable), `stream-interrupted` (retryable), `conversation-not-found` (not retryable; the same response is used whether the conversation is missing or belongs to someone else).

| Event | Payload | When |
|---|---|---|
| `token` | `{ "text": string }` | Each streamed text chunk (word-level) |
| `tool_start` | `{ "tool": string, "label": string }` | A tool begins. `label` is the UI text, e.g. "Searching the web..." |
| `tool_end` | `{ "tool": string, "ok": boolean, "summary": string }` | A tool finishes. `summary` is short and user-safe |
| `memory_recalled` | `{ "memory_id": string, "content": string, "source_date": string, "type": "episodic" \| "semantic" \| "procedural" }` | A memory was used in this reply |
| `memory_saved` | `{ "memory_id": string, "content": string }` | A memory was written (sent on the next turn, not mid-stream) |
| `emotion` | `{ "label": "neutral" \| "calm" \| "joyful" \| "focused" \| "concerned", "valence": number, "arousal": number }` | Emotion reading for the turn (drives the orb tint) |
| `orb_state` | `{ "state": "idle" \| "listening" \| "thinking" \| "speaking" \| "interrupted" \| "error" }` | Orb transitions |
| `done` | `{ "conversation_id": string, "message_id": string, "provider": string }` | Reply complete. `provider` is the LLM provider that answered (for transparency) |
| `error` | `{ "code": string, "message": string, "retryable": boolean }` | Turn failed. Friendly `message`; no provider internals |

Ordering guarantees: `token` events for a turn arrive in order. `done` or `error` is always the last event of a turn.

Example stream:

```
event: orb_state
data: {"turn_id":"t1","seq":1,"state":"thinking"}

event: memory_recalled
data: {"turn_id":"t1","seq":2,"memory_id":"m9","content":"Prefers concise answers.","source_date":"2026-11-12","type":"procedural"}

event: tool_start
data: {"turn_id":"t1","seq":3,"tool":"reminder","label":"Setting a reminder..."}

event: tool_end
data: {"turn_id":"t1","seq":4,"tool":"reminder","ok":true,"summary":"Reminder set for Friday."}

event: token
data: {"turn_id":"t1","seq":5,"text":"Done. "}

event: done
data: {"turn_id":"t1","seq":6,"conversation_id":"c1","message_id":"msg1","provider":"groq"}
```

## 5. Voice

### `POST /api/v1/voice/stt`

Fallback speech-to-text when the browser Web Speech API is unavailable.

- Request: `multipart/form-data` with `audio` (WebM/Opus or WAV, max 10MB, max 60 seconds) and optional `language` (BCP-47).
- Response `200`: `{ "transcript": string, "language": string, "provider": string, "duration_ms": number }`.

### `POST /api/v1/voice/tts`

Text to speech, streamed in chunks.

- Request: `{ "text": string (max 2,000 chars), "voice": string | null, "format": "pcm16" | "mp3" }`.
- Response: chunked audio stream. Content type `audio/pcm` or `audio/mpeg`. Header `X-Voice-Provider`.
- The client must also receive captions: the same text is already in the chat stream.

### `WS /api/v1/voice/realtime` (feature flag `FEATURE_REALTIME_VOICE`)

Full-duplex voice (Pipecat or LiveKit Agents). Disabled by default. Returns `404` when the flag is off.

- Client sends binary PCM16 frames at 16kHz mono, plus JSON control messages `{ "type": "start" | "stop" | "interrupt" }`.
- Server sends binary audio frames plus JSON events with the same names as section 3.

## 6. Conversations

### `GET /api/v1/conversations`

Lists the user's conversations, newest first. Phase 2 implements `limit` and `cursor`; `q` (title search) arrives later.

Query: `limit` (default 20, max 100), `cursor` (ISO timestamp from `next_cursor`).
Response: `{ "items": [{ "id", "title", "mode", "created_at", "updated_at", "message_count" }], "next_cursor": string | null }`.

### `GET /api/v1/conversations/{id}`

Returns the conversation with messages.

Response: `{ "id", "title", "mode", "created_at", "messages": [{ "id", "role": "user" | "assistant", "content", "created_at", "memories_used": [string] }] }`.

Status codes: `404` if the conversation does not exist or belongs to another user (never `403`, to avoid leaking existence).

### `DELETE /api/v1/conversations/{id}`

Deletes a conversation and its messages. Episodic memories derived from it are kept unless the user also deletes them.

## 7. Memories

Memory object:

```json
{
  "id": "0190f2c4-2222-7000-8000-000000000002",
  "type": "semantic",
  "content": "Sharath is preparing for GenAI interviews.",
  "confidence": 0.9,
  "importance": 8,
  "pinned": false,
  "source_message_id": "msg-123",
  "created_at": "2026-11-12T09:14:00Z",
  "last_accessed_at": "2026-11-20T18:02:00Z",
  "last_confirmed_at": "2026-11-18T10:00:00Z"
}
```

### `GET /api/v1/memories`

Query: `type` (`episodic` | `semantic` | `procedural`), `q` (search text), `pinned` (bool), `limit`, `cursor`.
Response: `{ "items": [Memory], "next_cursor": string | null }`. Superseded and deleted memories are never returned.

### `PATCH /api/v1/memories/{id}`

Edit content or pin state. Body: `{ "content"?: string (max 500 chars), "pinned"?: boolean }`. Editing content re-embeds the memory and sets `confidence` to 0.95 (user-confirmed).
Response: the updated Memory. `404` for another user's memory.

### `DELETE /api/v1/memories/{id}`

Soft-deletes the memory (`deleted_at`). Excluded from recall immediately. Hard-deleted within 30 days. Response `204`.

### `GET /api/v1/memories/export`

Returns the user's memories and conversations as one JSON document. `Content-Disposition: attachment; filename="optimus-export-<date>.json"`. Rate-limited to 1 request per 10 minutes.

### `DELETE /api/v1/memories`

Wipes all memories and conversations for the user. Requires body `{ "confirm": "DELETE ALL" }`. Response `202` (executed by a job). Audited.

## 8. Check-ins

### `GET /api/v1/checkins`

Query: `due` (bool, default `true` returns those whose `due_at` is past and not completed).
Response: `{ "items": [{ "id", "due_at", "prompt", "source_memory_id", "status": "pending" | "done" | "dismissed" }] }`.

### `PATCH /api/v1/checkins/{id}`

Body: `{ "status": "done" | "dismissed" }`. Response: the updated check-in.

## 9. Preferences

### `PATCH /api/v1/me/preferences`

Body (all optional):

```json
{
  "mode": "friend",
  "voice": { "enabled": true, "voice_id": "af_heart", "speed": 1.0 },
  "language": "en",
  "persona_tweaks": { "humour": "light", "formality": "casual" },
  "theme": "dark",
  "reduced_motion": false,
  "retention": { "mode": "keep_forever" }
}
```

Response: the full preferences object. Validation: `mode` in the enum; `speed` between 0.5 and 2.0; `retention.mode` is `keep_forever` or `days` (with `days` between 30 and 3650).

### `GET /api/v1/me`

Returns the current user's profile and preferences.

## 10. Health and operations

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /health` | none | Liveness. Returns `200 {"status":"ok"}` if the process runs. |
| `GET /ready` | none | Readiness. Checks Postgres and Redis. Returns `503` when a dependency is down. |
| `GET /metrics` | token (`METRICS_TOKEN`) | Prometheus / OpenTelemetry metrics. Never public. |

## 11. Versioning

The API is `v1`. Breaking changes create `v2` and keep `v1` for at least one release. Additive changes (new optional fields, new event types) are allowed in `v1`; clients must ignore unknown fields and unknown event names.
