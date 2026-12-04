# Free tier limits, providers and failover

> **Verify before you rely on these numbers.** Free-tier limits change often. This page was written from knowledge available at the time of writing and is marked with "verify" where a figure should be checked against the provider's current pricing page before Phase 2 (LLM router) and before Phase 7 (launch). Record the date of each check in the table at the bottom.

Model IDs are **never** written in code. They live in `.env` (see `.env.example`). This page names the families only.

## 1. LLM providers and failover order

Default order (`LLM_PROVIDER_ORDER=groq,gemini,openrouter,ollama`):

| Order | Provider | Why here | Typical free-tier shape (verify) | Config keys |
|---|---|---|---|---|
| 1 | **Groq** | Lowest latency for chat and voice | Free API key, per-model requests-per-minute and tokens-per-day caps | `GROQ_API_KEY`, `GROQ_MODEL` |
| 2 | **Google AI Studio (Gemini)** | Long context, good reasoning, generous free quota | Free key, per-model RPM and RPD caps; EU and some regions restricted | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| 3 | **OpenRouter `:free` models** | Many models behind one key | Models with the `:free` suffix; shared capacity, lower limits, may queue | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` |
| 4 | **Ollama (local)** | Offline, dev, last resort | No cost. Speed depends on the machine | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |

Optional: **Cerebras** (free tier, fast inference) can be added at position 1 or 2 through `LLM_PROVIDER_ORDER` with no code change, once its adapter config is set.

### 1.1 Failover rules

- Retry the same provider once on a network error or a 5xx, with 300ms backoff and jitter.
- On `429` or a `quota` error, move to the next provider immediately and mark the first as cooling down for `LLM_COOLDOWN_SECONDS` (default 60).
- On `4xx` other than `429` (bad request, auth), do not retry; log it as a configuration error and move on.
- A reply is only reported as failed when every provider in the chain fails. The user then sees the friendly error state with retry.
- The `done` event reports the provider that answered.
- Every attempt is logged with provider, model, latency, status and token counts, and traced in Langfuse.

The failover chain is tested in CI by forcing 429 and 503 responses from a fake provider (Phase 2).

## 2. Embeddings

| Option | Where it runs | Cost | Notes |
|---|---|---|---|
| **BGE-small-en-v1.5** via fastembed (default) | Local, CPU | Free | 384 dimensions. Fast enough on CPU for chat-scale retrieval |
| `nomic-embed-text` via Ollama | Local | Free | 768 dimensions. Good alternative if Ollama is already running |
| Gemini embedding endpoint | Remote | Free tier (verify caps) | Fallback only. Sends user text to Google; subject to the same PII masking |

The embedding dimension is set in config. Changing it requires a migration and a re-embed job. Do not change it casually.

## 3. Speech

| Function | Primary | Fallback | Cost |
|---|---|---|---|
| Speech-to-text (browser) | Web Speech API | none needed | Free, but Chrome and Safari behave differently and some browsers have none |
| Speech-to-text (server) | faster-whisper (local, CPU, small or base model) | Groq Whisper (free tier, verify caps) | Free |
| Text-to-speech | Kokoro-82M (open weights, local) | Piper (CPU, local) | Free |
| Text-to-speech (last resort) | Browser `speechSynthesis` | none | Free |

## 4. Tools and data

| Service | Free tier | Used for | Key needed |
|---|---|---|---|
| `ddgs` (DuckDuckGo) | Free library, rate-limited by the search site | Web search (default) | No |
| Tavily | Free tier (verify monthly credits) | Web search (optional) | Yes, `TAVILY_API_KEY` |
| Open-Meteo | Free for non-commercial use (verify terms) | Weather | No |
| Wikipedia REST API | Free | Summaries | No |
| trafilatura | Open source library | URL reader | No |

## 5. Infrastructure

| Service | Free tier (verify) | Used for | Notes |
|---|---|---|---|
| **Supabase** | Free project, paused after inactivity, limited DB size | Postgres + pgvector, Auth (option) | Enable the `vector` extension. Pausing causes cold starts; document the keep-alive option |
| **Neon** | Free project with a small compute quota and storage cap | Postgres + pgvector (alternative) | Scale-to-zero causes cold starts |
| **Upstash Redis** | Free database with a daily command cap | Cache, rate limits, job queue | Choose a region close to the backend |
| **Vercel** | Hobby plan | Frontend hosting | Non-commercial terms on Hobby; check before any commercial use |
| **Render** | Free web service, sleeps after inactivity | Backend (option 1) | Cold starts of tens of seconds |
| **Koyeb** | Free instance (verify) | Backend (option 2) | Limited instances |
| **Fly.io** | Trial or small allowance (verify, changed recently) | Backend (option 3) | Check current policy before choosing |
| **Hugging Face Spaces** | Free CPU Space | Demo backend (option 4) | Good for demos; not for production traffic |
| **GitHub Actions** | Free minutes for public repos | CI, builds, Trivy, deploy | Public repo keeps minutes generous |
| **Dependabot** | Free | Dependency updates | Enabled in `.github/dependabot.yml` |
| **Sentry** | Developer free tier | Errors, both apps | Set a low sample rate for traces |
| **Langfuse Cloud** | Hobby free tier (verify) | LLM traces | Self-host with Docker Compose for unlimited use |
| **Grafana Cloud** | Free tier (verify) | Metrics dashboards | OpenTelemetry exporter |
| **Ollama** | Free, local | Local LLM and embeddings | Not hosted; runs in Docker Compose for dev |

## 6. Auth

| Option | Free tier | Decision |
|---|---|---|
| Supabase Auth | Free within project limits | **Recommended** (see ADR 0005) |
| Auth.js | Open source | Alternative if we move off Supabase |

Email magic link and Google OAuth both on the free tier.

## 7. Cost guardrails

- Hard monthly budget alerts on every paid-capable account, even free ones where the provider offers them.
- Per-user daily token budget in Redis (`DAILY_TOKEN_BUDGET_PER_USER`). When exceeded, the user sees a friendly limit message, not an error.
- Global circuit breaker: if free-tier quota for a provider is exhausted, its cooldown is extended to the reset time.

## 8. Verification log

| Item | Last checked | Checked by | Result |
|---|---|---|---|
| Groq limits | not yet checked | — | verify in Phase 2 |
| Gemini limits | not yet checked | — | verify in Phase 2 |
| OpenRouter `:free` availability | not yet checked | — | verify in Phase 2 |
| Supabase free tier | not yet checked | — | verify in Phase 1 |
| Upstash free tier | not yet checked | — | verify in Phase 1 |
| Render, Koyeb, Fly.io | not yet checked | — | verify in Phase 7 |
