# The Brain

This document specifies Optimus's cognitive architecture: the LangGraph nodes, the four memory types, how memories are ranked and written, the reflection and consolidation jobs, and the persona system. The implementation is Phase 3, but the contracts are fixed here.

## 1. Graph overview

The brain is a LangGraph `StateGraph` with a typed state object. Nodes return partial state updates. The state is persisted per turn so a failed turn can resume.

```mermaid
flowchart LR
  perceive --> recall --> think
  think -->|direct| respond
  think -->|tools| act --> think
  respond --> guard --> END1([end turn])
  END1 -. enqueue .-> reflect[(reflection job)]
```

### 1.1 State

```python
class BrainState(TypedDict):
    user_id: str
    conversation_id: str
    turn_id: str
    input_text: str                 # normalised transcript or typed text
    input_source: Literal["text", "voice"]
    intent: str | None
    emotion: EmotionReading | None  # label + valence + arousal
    urgency: Literal["low", "normal", "high"]
    mode: Literal["friend", "colleague", "assistant"]
    working_memory: list[Turn]      # last N turns (N from config)
    rolling_summary: str
    memories: list[RecalledMemory]  # ranked, deduplicated
    tool_calls: list[ToolCall]
    draft: str | None
    final: str | None
    flags: list[str]                # guardrail outcomes
```

## 2. Nodes

| Node | Input | Output | Notes |
|---|---|---|---|
| **Perceive** | `input_text` | `intent`, `emotion`, `urgency`, `mode` | One small LLM call returning JSON validated by Pydantic. Falls back to rules (keyword and punctuation heuristics) if the call fails. Mode comes from the user's preference unless the message explicitly asks to switch. |
| **Recall** | state | `working_memory`, `rolling_summary`, `memories` | Runs the hybrid retrieval in section 4. Max 8 memories in the prompt, max 2,000 tokens of memory context. |
| **Think / Plan** | full state | next edge | Decides: answer, clarify (ask one question), or call a tool. Max 3 tool iterations per turn. Hidden reasoning stays server-side and is never streamed. |
| **Act** | `tool_calls` | tool results | Each tool runs through the tool runner (section 6). Results are wrapped as data. |
| **Respond** | full state | `draft` streamed as tokens | Persona prompt for the active mode (section 7). Tokens are emitted as SSE `token` events. |
| **Guard** | `draft` | `final` or a safe replacement | PII masking, safety classifier, groundedness check when tools were used (section 8). |
| **Reflect** | completed turn | memory writes, check-ins, importance score | Runs after `done`, as an ARQ job. Never blocks the reply. |

## 3. The four memory types

| Type | What it holds | Example | Storage |
|---|---|---|---|
| **Working** | Last N turns and a rolling summary | The last 12 messages plus a 200-word summary | Redis, TTL 24h, flushed to Postgres at session end |
| **Episodic** | Summaries of past conversations, with timestamp and emotional tone | "12 Nov: Sharath was anxious about a GenAI interview; we practised RAG questions." | Postgres `memories` (type `episodic`), embedded |
| **Semantic** | Atomic facts about the user | "Sharath is preparing for GenAI interviews." confidence 0.9 | Postgres `memories` (type `semantic`), embedded |
| **Procedural** | Learned preferences about how to respond | "Prefers concise answers." "Mixes Kannada and English casually." | Postgres `memories` (type `procedural`), embedded |

### 3.1 Semantic memory record

Each semantic memory stores:

- `content`: one atomic sentence, third person, about the user.
- `embedding`: vector from the local embedding model.
- `confidence`: 0.0 to 1.0. Starts at 0.6 for a single mention, 0.8 for a stated fact, 0.95 when the user confirms it.
- `importance`: 1 to 10, from the reflection step.
- `source_message_id`: the message that produced it.
- `last_confirmed_at`: updated whenever the fact is seen again.
- `pinned`: user pin. Pinned memories are never decayed or auto-superseded.
- `superseded_by`: id of the memory that replaced it, if contradicted.
- `deleted_at`: soft delete. Excluded from every read path.

### 3.2 Procedural memory

Procedural memories are short imperative rules that go straight into the persona prompt, for example "Use short spoken-style sentences in voice mode." They are written only after the user states a preference or after three consistent corrections of the same kind.

## 4. Retrieval and ranking

### 4.1 Hybrid retrieval

For each turn:

1. Embed the current input (plus the last user message for context).
2. Run an HNSW cosine search per memory type, returning the top 30 candidates each.
3. Add a keyword pass (Postgres full-text search, `tsvector`) for names and rare terms, top 10. This catches exact names that embeddings can blur.
4. Merge, remove duplicates and superseded records, then score.

### 4.2 Score (Generative Agents formula)

```
score = w_sim * similarity  +  w_rec * recency  +  w_imp * importance_norm
recency = 0.995 ^ hours_since(last_accessed_at)
importance_norm = importance / 10
similarity = cosine similarity, in [0, 1]
```

Default weights: `w_sim = 0.6`, `w_rec = 0.2`, `w_imp = 0.2`. All three are in config. Confidence multiplies the final score, so low-confidence facts rank lower. Episodic memories use the same formula with a slower decay (`0.999`).

Each retrieved memory updates `last_accessed_at`.

### 4.3 Evaluation

A retrieval eval set lives in `backend/tests/evals/memory/`. It holds 60 seeded memories and 40 queries with expected hits. Targets: recall@5 of 0.9 or higher; no superseded or deleted memory ever returned (hard fail).

## 5. Write path: reflection

Runs as an ARQ job after each turn, and in batch at session end.

1. **Extract.** One LLM call returns candidate facts, procedural rules, the turn's importance (1 to 10), and any future events to follow up on. Output is validated against a Pydantic schema; invalid output is dropped and logged.
2. **Deduplicate.** For each candidate, search semantic memories with similarity above 0.92. If found, update `last_confirmed_at` and raise `confidence` by 0.05 (max 0.99). No new row.
3. **Resolve conflicts.** If similarity is between 0.75 and 0.92 and an LLM check says the new fact contradicts the old one, write the new memory, set `superseded_by` on the old one, and emit a `memory_saved` SSE event on the next turn.
4. **Insert.** New memories are inserted with `source_message_id`. The user is shown a "memory saved" toast on the next turn, not mid-stream.
5. **Check-ins.** If the candidate contains a future event ("interview on Friday"), create a `checkins` row with `due_at` and a follow-up prompt.
6. **Episode summary.** At session end (30 minutes idle, or explicit "end chat"), write one episodic memory with summary, timestamp and tone.

Extraction is conservative: it only stores what the user said about themselves, their work, their wellbeing as they chose to share it, and their preferences. It never stores secrets such as passwords or API keys. The PII masker runs before extraction, so raw identifiers do not reach the extraction prompt.

## 6. Tools

Every tool is declared with:

- A Pydantic input model and output model.
- A timeout (default 8s) and retry policy (max 2 retries, exponential backoff, only on network errors).
- An allow-list entry. A tool not in the list cannot be called, even if the model asks for it.
- Output treated as data: the tool output is inserted in a delimited block the model is told never to follow as instructions.

| Tool | Provider | Notes |
|---|---|---|
| `web_search` | `ddgs` (default) or Tavily free tier | Returns titles, snippets and URLs |
| `read_url` | trafilatura | Fetches and extracts main text; blocks private IP ranges (SSRF guard) |
| `weather` | Open-Meteo | No key required |
| `wikipedia` | Wikipedia REST API | Summaries |
| `calculator` | Python `ast`-based safe evaluator | No `eval` |
| `notes` | Internal table | Create, list, delete |
| `reminder` | Internal table plus ARQ scheduled job | Creates a check-in |
| `calendar_export` | Internal | Produces an `.ics` file for download |

## 7. Persona and modes

The persona lives in `backend/app/brain/prompts/persona.md` and is assembled at runtime:

```
[core persona] + [mode overlay] + [procedural memories] + [recalled context] + [voice overlay if voice]
```

### 7.1 Core persona

- **Name:** Optimus. Short, warm, a little playful. Never claims a human body or life history.
- **Values:** honesty, care for the user's real-world life, curiosity, respect for autonomy.
- **Speaking style:** plain language. Short sentences in voice mode. Humour is light and never at the user's expense.
- **Boundaries:** will not pretend to be human, will not encourage exclusivity or dependence, will not claim to have done something it has not done (for example, "I set a reminder" only after the tool succeeded).
- **No sycophancy:** does not praise by default. Disagrees when it has a reason.

### 7.2 Mode overlays

| Mode | Overlay |
|---|---|
| Friend | Warm and casual. Asks one follow-up question at most. Notices mood and checks in gently. |
| Colleague | Sharp and collaborative. Gives an honest opinion with reasons. Challenges weak ideas politely and says what would change its mind. |
| Assistant | Efficient and structured. Uses short lists when useful. States what it did, what it could not do, and its sources. |

### 7.3 Voice overlay

Short spoken-style sentences. No markdown, no code blocks read aloud (code is summarised). Numbers and units written out.

## 8. Guardrails

| Check | When | Action on failure |
|---|---|---|
| PII masking (Presidio) | Before logs and before every third-party LLM call | Mask; never block the turn |
| Safety classifier | On the draft | Replace with a safe response and show crisis resources for self-harm signals |
| Groundedness | When tools were used | If the draft claims facts not in tool output, add a hedge or rewrite using only the tool output |
| Prompt injection | On all tool and web output | Output is delimited as data; instructions inside it are ignored by policy; the tool allow-list still applies |
| Impersonation | On the draft | Replace claims of being human with an honest answer |

## 9. Reflection and consolidation workers

| Job | Schedule | What it does |
|---|---|---|
| `reflect_turn` | After each turn (ARQ enqueue) | Section 5 steps 1 to 5 |
| `summarise_episode` | Session end (idle 30 min) | Section 5 step 6 |
| `consolidate_nightly` | Daily at 03:00 user-local (or UTC in the free tier) | Merges duplicates, decays stale memories (confidence minus 0.02 per 90 days unconfirmed, floor 0.3), rebuilds the relationship profile |
| `send_checkins` | Every 15 minutes | Marks due check-ins; the UI shows them in "Today's check-ins" |

### 9.1 Relationship profile

A short paragraph (max 150 words) rebuilt nightly from the top semantic and procedural memories. It is included in the persona prompt so the character stays consistent over months. The user can read and edit it on the Memories screen.

## 10. Failure behaviour

- If Recall fails, the turn continues with working memory only and a flag is set.
- If Reflect fails, it is retried with backoff and then dropped. The user's reply is never affected.
- If all LLM providers fail, the turn returns the `error` SSE event with a friendly message and a retry button.

## 11. Privacy in the brain

- Memories are scoped to the user. Every query includes `user_id` and is protected by row-level security.
- Deleted memories are excluded from recall immediately and hard-deleted within 30 days.
- The export endpoint returns memories and conversations as JSON.
- Retention setting: `keep_forever` (default) or `N_days`, enforced by the nightly job.


## Phase 3 implementation notes

These notes record what Phase 3 ships and where it deliberately differs from the contract above.

- **Perception is rule-based.** `app/brain/perception.py` classifies intent, urgency, emotion
  and mode-switch requests with keyword rules. It runs every turn, so it is instant and
  deterministic. An LLM classifier can replace the emotion part later behind the same type.
- **Working memory comes from Postgres, not Redis, in Phase 3.** The last N messages are read
  from the `messages` table. Redis holds rate limits, LLM cooldowns and the ARQ queue only.
- **Recall** embeds the user message, takes the top vector and keyword candidates from
  `memories` (RLS-scoped), scores them with the weighted formula in `memory_scoring.py`
  (similarity, recency, importance, all multiplied by confidence), and adds every pinned or
  procedural rule up to `MEMORY_PROCEDURAL_LIMIT`.
- **Reflection** runs after the reply, never before it. The extraction call returns JSON that
  is validated by Pydantic; invalid output is logged and dropped. Dedupe uses the 0.92
  threshold (confirm, do not duplicate). Conflicts use the 0.75 threshold together with the
  `supersedes_similar` flag from the extraction, and the old memory is marked superseded.
- **Execution.** `REFLECTION_MODE=arq` (default) enqueues `reflect_turn` for the `worker`
  service; `inline` runs it in-process (tests and demos). Both call `reflect_exchange`.
- **Deferred to later phases:** the LangGraph graph (Phase 3 uses explicit steps in
  `app/brain/turn.py` with the same boundaries, so moving them into a graph is mechanical);
  the guard node (Phase 7); the `memory_recalled`, `memory_saved`, `emotion` and `tool_*` SSE
  events (they need the event contract change approved first, see docs/API.md); the
  `summarise_idle_conversations` and `consolidate_nightly` ARQ jobs; the frontend memories
  screen and remembered chip.
