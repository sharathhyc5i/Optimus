# Security Policy

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report privately through GitHub: **Security → Report a vulnerability** on this repository. If that is unavailable, email the maintainer (Sharath, via the GitHub profile at https://github.com/sharathhy).

Please include steps to reproduce, the affected commit or version, and the impact you expect. You will get an acknowledgement within 72 hours. Fixes for confirmed issues are released as soon as they are tested; you will be credited unless you ask not to be.

## Supported versions

Optimus is pre-release. Only the `main` branch is supported until the first tagged release.

## Scope

In scope:

- The web app (`frontend/`), the API (`backend/`), the worker jobs, and the Docker images.
- Authentication, authorisation and per-user data isolation (row-level security).
- Prompt injection that causes tool misuse, data exfiltration, or policy bypass.
- Leakage of memories, conversations or PII into logs, traces or third-party LLM payloads.
- SSRF through the URL reader tool.

Out of scope:

- Issues in third-party providers (Groq, Google, OpenRouter, Supabase, Upstash) that are not caused by Optimus configuration. Report those to the provider.
- Social engineering, physical attacks, and denial of service by volume against free-tier infrastructure.

## Security design (summary)

| Area | Control |
|---|---|
| Secrets | Only in environment variables. Validated at startup. Never in code, prompts, logs or test fixtures. Pre-commit runs gitleaks. |
| Auth | Every endpoint except health checks requires a valid token. Tokens checked on each request. |
| Isolation | Row-level security on every user table. Queries always include `user_id`. Tests verify that user A cannot read or write user B's rows. |
| Input limits | Request body size limits. Message length 8,000 characters. Audio size and duration limits. |
| Rate limiting | Redis token bucket per user and per IP. Stricter limits on export and wipe. |
| Prompt injection | Tool and web output is wrapped as data. Tool allow-list enforced in code, not in the prompt. Model output cannot trigger tools outside the allow-list. |
| SSRF | `read_url` resolves the host and blocks private, loopback, link-local and metadata address ranges, and re-checks after redirects. |
| PII | Presidio masks PII before logs, traces and third-party LLM calls. |
| CORS | Allow-list only. No wildcard with credentials. |
| Headers | Strict CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` (microphone allowed for the app origin only). |
| Containers | Multi-stage builds, non-root user, read-only filesystem where possible, health checks. Trivy scans in CI. |
| Dependencies | Lockfiles committed. Dependabot enabled. |
| Audit | Account-level actions (export, wipe, preference changes) written to `audit_log`. |
| Logs | Structured JSON. No message bodies at INFO level. No tokens, cookies or API keys. |

## Data handling

- Conversations and memories are stored in the user's own Postgres rows.
- Memory export and wipe are available to the user at any time.
- Third-party LLM providers receive masked text. Their own retention policies apply to what they receive; the free tiers may use data to improve models. This is stated in the privacy disclosure and in Settings. Users can choose the local Ollama provider to keep everything on their own machine.
- Retention is configurable; the default keeps data until the user deletes it.

## Known limitations (Phase 0)

- No application code exists yet, so none of these controls are implemented. They are the acceptance criteria for Phases 1 to 7.
- The free-tier hosts may have shared infrastructure. Do not store data you cannot afford to lose on a free instance without your own backup.
