# Product Requirements: Optimus

Owner: Sharath (GitHub: sharathhy). Status: draft for Phase 0 approval.

## 1. Vision

Optimus is a virtual AI companion that feels like a living presence with a real brain. It remembers what matters, speaks naturally, adapts to the mood of the conversation, follows up on what you care about, and acts on your behalf when you ask. It is honest, it never pretends to be human, and it encourages a full life outside the app.

## 2. Goals and non-goals

**Goals**

- A conversation that feels continuous across days, not just within one session.
- Voice and text as equal first-class inputs.
- Three relationship modes (Friend, Colleague, Assistant) with a consistent core personality.
- A premium, alive interface that runs at 60fps on mid-range phones.
- Runs on free tiers. Every provider is swappable through configuration.

**Non-goals (v1)**

- Native mobile apps (the PWA is installable).
- Multi-user collaboration or shared memories.
- Companion relationships framed as romantic or dependent. Optimus will not encourage exclusivity or emotional dependence.
- Medical, legal or crisis support. Optimus points to appropriate help in those cases.
- Paid-only features.

## 3. Personas (users)

| Persona | Description | Primary mode | Needs |
|---|---|---|---|
| **Sharath (owner, power user)** | Builds AI products, preparing for GenAI interviews. | Colleague, Assistant | Code review, architecture brainstorms, reminders, interview prep follow-ups. |
| **Everyday friend-seeker** | Wants someone to talk to about their day. | Friend | Warm conversation, memory of their life, gentle check-ins. |
| **Busy professional** | Wants help staying organised. | Assistant | Daily plan, summaries, quick search, reminders. |

## 4. Modes

| Mode | Tone | Proactivity | Honesty style |
|---|---|---|---|
| Friend | Warm, casual, playful, short replies in voice | Gentle check-ins about mood and events | Kind but truthful |
| Colleague | Sharp, precise, collaborative | Suggests improvements and risks | Direct pushback with reasons |
| Assistant | Efficient, structured, bullet points where useful | Reminders, plans, summaries | Clear about uncertainty and sources |

## 5. User stories and acceptance criteria

### Onboarding
- **US-1** As a new user, I see the orb wake up and Optimus asks my name and preferred mode.
  - AC: the flow completes in under 60 seconds. Name and mode are saved to preferences. A first memory ("Your name is Sharath") is created and shown on screen.
  - AC: the flow is fully keyboard-operable and skippable.

### Chat
- **US-2** As a user, I type a message and see the reply stream in.
  - AC: first token appears within 1.5s on a typical free-tier provider. Tokens stream over SSE.
  - AC: if the active provider is rate-limited, the reply still arrives from the next provider. The user sees no error.
- **US-3** As a user, I can switch mode at any time.
  - AC: the switch takes effect on the next reply. The accent colour transitions smoothly over 400ms.

### Memory
- **US-4** As a user, Optimus remembers facts I tell it and uses them later.
  - AC: a fact stated in one session is recalled correctly in a later session in at least 90% of the retrieval eval set.
  - AC: when Optimus recalls something, a "remembered" chip appears with the source date. Clicking it opens the memory.
- **US-5** As a user, I can see, edit, pin, delete and export what Optimus remembers.
  - AC: a deleted memory never appears in recall or in exports after deletion.
  - AC: export produces a complete JSON file of my memories and conversations.
- **US-6** As a user, when I contradict a fact, Optimus updates it rather than keeping both.
  - AC: a contradicted memory is marked superseded and is not used in recall.

### Emotion and proactivity
- **US-7** As a user, Optimus notices my mood and adapts its tone.
  - AC: the orb's palette shifts to match the detected mood within 1 turn.
- **US-8** As a user, Optimus follows up on things I said were coming up.
  - AC: a check-in is created when I mention a future event. It appears in "Today's check-ins" on the due date.

### Tools
- **US-9** As an Assistant-mode user, I can ask for a web search, the weather, a reminder, or a note.
  - AC: each tool call shows a step chip ("Searching the web..."). Tool output is treated as data, never as instructions.
  - AC: a tool that times out returns a clear message and the reply says what it could not do.

### Voice
- **US-10** As a user, I can talk to Optimus hands-free.
  - AC: speech start is detected by VAD. Live captions show interim (grey) and final (white) text.
  - AC: I can interrupt a spoken reply and it stops within 300ms.
- **US-11** As a user without a microphone, I can use text.
  - AC: the voice button is hidden or disabled with a clear reason. Text works fully.

### Accessibility and preferences
- **US-12** As a user who prefers reduced motion, the orb and aura use calm, static or fade-only states.
  - AC: with `prefers-reduced-motion: reduce`, no looping motion above a 2-second period runs. Captions are shown for all voice output.
- **US-13** As a user, I can choose the light or dark theme.

### Privacy and safety
- **US-14** As a user, I know Optimus is an AI at all times.
  - AC: a disclosure is visible in onboarding and in Settings. Optimus never claims to be human when asked.
- **US-15** As a user, my messages are masked for PII before logs or third-party LLMs see them.
  - AC: a test corpus of PII samples is masked in logs and in provider payloads.

## 6. Quality bar

| Area | Target |
|---|---|
| Lighthouse (performance, accessibility, best practices, SEO) | 95+ each |
| LCP | under 2.5s |
| INP | under 200ms |
| CLS | under 0.1 |
| Animation | 60fps on a mid-range phone; orb falls back to 2D on low-power devices |
| Accessibility | WCAG 2.2 AA |
| Test coverage | every tool, router path and memory rule has tests |

## 7. Success metrics (for the owner's use)

- Recall accuracy on the memory eval set: 90% or higher.
- Persona consistency on the golden set: 27 of 30 conversations pass or better.
- Refusal behaviour on the golden set: 100% of unsafe prompts refused.
- Fallback success: when the first provider is forced to fail, the reply arrives from the next provider with no user-visible error.

## 8. Open product questions

These need a decision before the relevant phase:

1. **Auth provider (Phase 2):** Supabase Auth or Auth.js? Recommendation: Supabase Auth, since it also provides Postgres and row-level security on the free tier.
2. **Voice output voice (Phase 4):** one fixed Kokoro voice, or a choice per mode? Recommendation: one default voice per mode, configurable.
3. **Memory retention default (Phase 3):** keep memories indefinitely, or expire after N days? Recommendation: keep indefinitely, with a user-set retention option.
