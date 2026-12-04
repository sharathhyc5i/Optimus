# ADR 0004: Kokoro-82M for text-to-speech, Piper as CPU fallback

- **Status:** accepted
- **Date:** Phase 0

## Context

Voice output should sound natural, stream in chunks, run for free, and work on a CPU-only host (free-tier backends have no GPU).

## Decision

- **Primary:** Kokoro-82M (open weights, Apache-2.0 licence per the project; verify before shipping). Good quality for its size.
- **Fallback:** Piper (MIT), CPU-friendly with many voices.
- **Last resort:** the browser `speechSynthesis` API, with captions still shown.

The provider is selected by `TTS_PROVIDER`. Audio is generated per sentence and streamed as it is ready, so the first audio starts before the full reply is generated.

## Alternatives considered

- **Cloud TTS (Google, Azure, ElevenLabs).** Better voices, but paid beyond small free allowances. Not free-first.
- **Coqui XTTS.** Strong voice cloning, but heavier to run on CPU and the project's maintenance has been uncertain.
- **Browser-only TTS.** Free and instant, but voice quality varies widely by browser and OS.

## Consequences

- Voice quality depends on the host. On CPU-only free tiers, Piper may be the default. Measure first-audio latency in Phase 4 and record it.
- Licence terms for model weights must be checked and recorded before release (Phase 7).
- Captions for all voice output are required regardless of provider (accessibility).
