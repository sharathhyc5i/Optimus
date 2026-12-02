# Architecture

Optimus is a companion that keeps memory across sessions, talks by voice or text, and calls tools when it needs to act. This document describes the system at four levels: context, containers, the brain graph, and the two main flows (voice and memory).

## 1. System context

```mermaid
flowchart TB
  user([Sharath]) -->|voice / text| optimus[Optimus PWA + API]
  optimus -->|LLM calls| llm[(Free LLM providers<br/>Groq, Gemini, OpenRouter, Ollama)]
  optimus -->|web search, weather, URL reader| web[(Public web APIs<br/>DuckDuckGo, Open-Meteo, Wikipedia)]
  optimus -->|errors| sentry[(Sentry free tier)]
  optimus -->|LLM traces| langfuse[(Langfuse)]
  optimus -->|auth| authp[(Supabase Auth / Auth.js<br/>Google OAuth)]
```

## 2. Containers

```mermaid
flowchart LR
  subgraph Browser
    pwa[Next.js App Router<br/>React, Motion, GSAP, R3F orb<br/>Silero VAD, Web Speech API]
  end
  subgraph Backend
    api[FastAPI<br/>SSE + WebSocket]
    brain[LangGraph brain<br/>nodes + tools + guardrails]
    router[LiteLLM router<br/>failover chain]
    stt[STT service<br/>Web Speech fallback: faster-whisper / Groq Whisper]
    tts[TTS service<br/>Kokoro-82M / Piper]
    workers[ARQ workers<br/>reflection, consolidation, check-ins]
  end
  subgraph Data
    pg[(Postgres + pgvector<br/>Supabase or Neon)]
    redis[(Redis<br/>Upstash)]
  end
  pwa -->|HTTPS, SSE| api
  pwa -->|WS feature flag| api
  api --> brain
  api --> stt
  api --> tts
  brain --> router
  brain --> pg
  brain --> redis
  workers --> pg
  workers --> router
  api --> redis
  workers --> redis
```

## 3. The brain: LangGraph state machine

Each user turn runs through this graph. Reflection runs after the response has been streamed, so it never adds latency to the reply.

```mermaid
flowchart TD
  start([user input]) --> perceive
  perceive[Perceive<br/>normalise, intent, emotion,<br/>urgency, active mode] --> recall
  recall[Recall<br/>working memory, episodic,<br/>semantic, procedural<br/>ranked by similarity x recency x importance] --> think
  think{Think / Plan} -->|answer directly| respond
  think -->|clarify| respond
  think -->|needs tools| act
  act[Act<br/>tool calls with schema,<br/>timeout, retries, allow-list] --> think
  respond[Respond<br/>stream tokens via SSE<br/>persona + mode overlay] --> guard
  guard[Guardrails<br/>PII masking, safety,<br/>groundedness if tools used] --> done([done event])
  done -. async .-> reflect
  reflect[Reflect<br/>extract facts, dedupe and resolve conflicts,<br/>score importance, summarise episode,<br/>create check-ins]
```

Node responsibilities are specified in [docs/BRAIN.md](docs/BRAIN.md).

## 4. Voice sequence

Hands-free voice uses in-browser VAD for turn-taking and barge-in. The server handles text and speech only when the browser cannot.

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant B as Browser (VAD + Web Speech)
  participant A as FastAPI
  participant G as LangGraph brain
  participant T as TTS (Kokoro / Piper)

  U->>B: speaks
  B->>B: Silero VAD detects speech start
  B-->>U: orb state = listening, live captions (interim, grey)
  B->>B: Web Speech API returns interim and final transcript
  alt Web Speech unavailable or poor
    B->>A: POST /voice/stt (audio chunk)
    A-->>B: transcript
  end
  B->>A: POST /chat/stream (final transcript)
  A->>G: run graph
  G-->>A: token events (SSE)
  A-->>B: token, orb_state=thinking, tool_start/tool_end
  A->>T: text chunks
  T-->>B: audio chunks (streamed)
  B-->>U: orb_state=speaking, amplitude drives orb, captions shown
  opt User barges in
    U->>B: speaks over reply
    B->>B: VAD fires, stop playback
    B->>A: cancel stream
    B-->>U: orb_state=interrupted, then listening
  end
```

## 5. Memory write and read flow

```mermaid
flowchart LR
  subgraph Read[Read path, before responding]
    q[Query = current message + mode] --> emb1[Embed locally<br/>bge-small / fastembed]
    emb1 --> search[pgvector HNSW search<br/>per memory type]
    search --> rank[Score = similarity x recency decay x importance]
    rank --> top[Top-k memories<br/>+ working memory from Redis]
    top --> prompt[Context for Respond node]
  end
  subgraph Write[Write path, after responding, async]
    turn[Finished turn] --> extract[LLM extracts candidate facts]
    extract --> dedupe{Similar memory exists?}
    dedupe -->|same fact| confirm[Update last_confirmed_at,<br/>raise confidence]
    dedupe -->|contradicts| resolve[Resolve conflict:<br/>keep newer, mark old superseded]
    dedupe -->|new| insert[Insert with source_message_id,<br/>confidence, importance]
    turn --> episode[Session end: episode summary<br/>with timestamp and tone]
  end
```

## Cross-cutting concerns

| Concern | Approach |
|---|---|
| Provider failover | `services/llm_router.py` wraps LiteLLM. On 429 or 5xx it moves to the next provider in `LLM_PROVIDER_ORDER`. See ADR 0003. |
| Auth and isolation | Every endpoint requires auth. Postgres row-level security keys every row to `user_id`. |
| Rate limiting | Redis token bucket per user and per IP. |
| Observability | JSON logs with request IDs, Langfuse traces for every LLM call, Sentry on both apps, OpenTelemetry metrics. |
| Privacy | PII masking (Presidio) before logs and before third-party LLM calls. Memory export and delete. |
| Degradation | No mic means text mode. No WebGL means a 2D orb. All LLMs down means a friendly error state with retry. |

## Decisions

Architecture decisions are recorded as ADRs in [docs/adr/](docs/adr/).
