# Design System

This document is the source of truth for tokens, type, spacing, motion and the orb state machine. Code reads these values from `frontend/styles/tokens.css` (created in Phase 1). Any change here changes the UI everywhere.

Inspiration only: ChatGPT Advanced Voice (breathing orb), Gemini Live (gradient waves), Siri on iOS 18 (screen-edge aura), Pi.ai (calm typography), Hume EVI (emotion-reactive visuals), ElevenLabs UI (orb and waveform), Linear, Vercel and Raycast (polish). No assets or branding are copied.

## 1. Principles

1. **Calm first.** Motion explains state. It never decorates for its own sake.
2. **Dark first, light supported.** Both themes are designed, not inverted.
3. **Respect the user.** `prefers-reduced-motion` and low-power devices get calm alternatives, not missing features.
4. **Accessible by default.** Colour is never the only signal. Every state has text.

## 2. Colour tokens

All colours are CSS custom properties on `:root`. Dark is the default. Light is applied with `[data-theme="light"]`.

### 2.1 Base surfaces

| Token | Dark | Light | Use |
|---|---|---|---|
| `--bg` | `#0B0D12` | `#F7F7FA` | Page background |
| `--bg-elevated` | `#12151C` | `#FFFFFF` | Cards, sheets |
| `--glass` | `rgba(255,255,255,0.06)` | `rgba(255,255,255,0.6)` | Glass panels (with `backdrop-filter: blur(20px)`) |
| `--glass-border` | `rgba(255,255,255,0.12)` | `rgba(15,20,30,0.08)` | 1px inner border |
| `--text` | `#EDEFF5` | `#0F131A` | Primary text |
| `--text-muted` | `#9AA3B2` | `#5B6474` | Secondary text |
| `--text-faint` | `#5D6677` | `#9AA3B2` | Captions, interim transcript |
| `--ring` | `#8AB4FF` | `#2D5BD6` | Focus ring (2px, offset 2px) |
| `--danger` | `#FF6B6B` | `#C62828` | Errors |

Contrast: `--text` on `--bg` and `--text-muted` on `--bg-elevated` both meet WCAG AA (4.5:1 for body text). Verify in Phase 1 with an automated check.

### 2.2 Mode accents

Switching mode animates these over 400ms (see motion tokens).

| Mode | Accent (dark) | Accent (light) | Gradient pair (dark) |
|---|---|---|---|
| Friend | `#FFB58A` (warm peach) | `#C9653A` | `#FFB58A` to `#FF7A9A` |
| Colleague | `#A88BFF` (focused violet) | `#6A4BD6` | `#A88BFF` to `#5B8CFF` |
| Assistant | `#6FD3C4` (calm teal) | `#128A7B` | `#6FD3C4` to `#5B8CFF` |

### 2.3 Emotion tints (orb and aura)

The orb palette blends toward the detected mood. Blend strength is capped at 35% so the mode accent always stays recognisable.

| Emotion | Tint | Hex (dark) |
|---|---|---|
| Neutral | none | (base mode accent) |
| Calm | calm blue | `#7FB3FF` |
| Joyful | warm peach | `#FFC79E` |
| Focused | focused violet | `#9C86FF` |
| Concerned | soft amber | `#FFC26B` |

## 3. Typography

| Role | Font | Notes |
|---|---|---|
| UI | Inter (fallback: Geist, system-ui) | Loaded from Google Fonts, `font-display: swap` |
| Display (greetings, onboarding) | Rounded display: "Nunito" (fallback: system rounded) | Used for 2 styles only |
| Mono (code) | JetBrains Mono | Shiki code blocks |

Fluid type scale using `clamp()`:

| Token | Size | Line height | Use |
|---|---|---|---|
| `--text-xs` | `clamp(0.75rem, 0.72rem + 0.15vw, 0.8125rem)` | 1.4 | Captions, chips |
| `--text-sm` | `clamp(0.875rem, 0.85rem + 0.1vw, 0.9375rem)` | 1.5 | Secondary |
| `--text-base` | `clamp(1rem, 0.96rem + 0.2vw, 1.0625rem)` | 1.6 | Body, messages |
| `--text-lg` | `clamp(1.125rem, 1rem + 0.5vw, 1.375rem)` | 1.4 | Headings in panels |
| `--text-display` | `clamp(2rem, 1.5rem + 2vw, 3.25rem)` | 1.1 | Greeting, onboarding |

Body text weight 400, headings 600, display 700.

## 4. Spacing, radius, elevation

- **Spacing scale (4px base):** `--space-1` 4px, `--space-2` 8px, `--space-3` 12px, `--space-4` 16px, `--space-6` 24px, `--space-8` 32px, `--space-12` 48px, `--space-16` 64px.
- **Mobile gutter:** 16px on each side. No horizontal page scroll at 360px width.
- **Radius:** `--radius-sm` 8px (chips), `--radius-md` 14px (inputs, buttons), `--radius-lg` 22px (panels), `--radius-pill` 999px (mode switcher).
- **Elevation (dark):** `--shadow-1` `0 1px 2px rgba(0,0,0,.4)`, `--shadow-2` `0 8px 24px rgba(0,0,0,.35)`, `--shadow-3` `0 24px 60px rgba(0,0,0,.45)`. Light theme uses lower-opacity versions of the same offsets.

## 5. Breakpoints

| Name | Min width | Notes |
|---|---|---|
| `sm` | 480px | Large phones |
| `md` | 768px | Tablets; sidebar appears |
| `lg` | 1024px | Desktop; sidebar and wide orb |
| `xl` | 1440px | Wide layouts |

Design for 360px first.

## 6. Motion

### 6.1 Durations

| Token | Value | Use |
|---|---|---|
| `--motion-instant` | 80ms | Press feedback |
| `--motion-fast` | 160ms | Hover, small toggles |
| `--motion-base` | 280ms | Panels, message enter |
| `--motion-slow` | 400ms | Mode re-theme, page transitions |
| `--motion-ambient` | 4000ms | Idle breathing cycle |

### 6.2 Easings

| Token | Curve | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(0.22, 1, 0.36, 1)` | Entrances |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` | Moves |
| `--ease-standard` | `cubic-bezier(0.2, 0, 0, 1)` | Default |

### 6.3 Springs (Motion library)

| Name | Stiffness | Damping | Mass | Use |
|---|---|---|---|---|
| `spring.snappy` | 500 | 35 | 1 | Buttons, chips |
| `spring.soft` | 260 | 26 | 1 | Message enter, panels |
| `spring.bounce` | 300 | 14 | 1 | Interrupted bounce only |
| `spring.layout` | 380 | 38 | 1 | Layout and `layoutId` pills |

### 6.4 Message and stream choreography

- Messages enter with `layout` and `spring.soft`, staggered 40ms.
- Streamed tokens fade in word by word: opacity 0 to 1 and blur 4px to 0 over 220ms, each word offset 30ms.
- Thinking skeleton: a 1.6s shimmer across a single line.
- Tool step chip: a 160ms cross-fade between labels, with the icon morphing.

### 6.5 Reduced motion

`useMotionPreference()` returns one of `full`, `reduced`. In `reduced`:
- Springs become 120ms fades.
- The orb stops displacement and uses a static gradient with an opacity pulse of 6 seconds or longer.
- The aura becomes a static tinted border.
- Stream tokens appear without blur.

## 7. Orb state machine

The orb is a React Three Fiber scene with a custom GLSL noise-displacement material and a bloom pass. It transitions between states with spring interpolation of its uniforms (`uDisplace`, `uSpeed`, `uHue`, `uScale`).

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Listening: VAD speech start
  Listening --> Thinking: final transcript or send
  Thinking --> Speaking: first TTS audio chunk
  Speaking --> Idle: playback ends
  Thinking --> Idle: reply finished without audio
  Listening --> Idle: no speech timeout
  Speaking --> Interrupted: user barge-in
  Interrupted --> Listening: VAD confirms speech
  Thinking --> Error: all providers failed
  Error --> Idle: retry or dismiss
  Idle --> Error: connection lost
```

| State | Visual | Uniform behaviour | Reduced motion |
|---|---|---|---|
| **Idle** | Slow breathing scale 0.98 to 1.02 over 4s. Soft colour drift. | `uScale` oscillates; `uSpeed` 0.2 | Static, opacity pulse 6s |
| **Listening** | Surface reacts to live mic amplitude. Edges ripple outward. | `uDisplace` = mic RMS (AnalyserNode), smoothed | Ring brightness follows amplitude |
| **Thinking** | Inner particles swirl faster. Gradient rotates. Subtle shimmer. | `uSpeed` 1.2; `uHue` rotates | Gradient rotates slowly, no swirl |
| **Speaking** | Displacement follows TTS amplitude. | `uDisplace` = TTS RMS (AnalyserNode) | Brightness follows amplitude |
| **Interrupted / Error** | Contract and recover bounce. Warm amber tint on error. | `spring.bounce` on `uScale`; `uHue` to amber | Single 300ms opacity dip |

Emotion tint changes `uHue` target over 800ms. Mode accent sets the base palette.

### 7.1 Fallbacks

| Condition | Fallback |
|---|---|
| No WebGL | 2D canvas radial gradient, same five states |
| Low-power device (`navigator.hardwareConcurrency <= 4` or battery saver) | 2D canvas |
| Reduced motion | See section 6.5 |
| Mobile | Lower bloom resolution (half-res pass); 2D if frame time exceeds 20ms for 2 seconds |

## 8. Screen-edge aura

- A conic gradient ring at the viewport edges, 24px thick, blurred 40px.
- Visible only in Listening and Speaking.
- Opacity follows audio amplitude (0.15 to 0.6). Rotation 12s per turn.
- Uses `transform` and `opacity` only, so it stays on the GPU.

## 9. Sounds

- Web Audio synthesised tones (no sample files needed). Total budget under 50KB.
- Three sounds: mic open (rising two-note), message sent (soft tick), memory saved (chime).
- Mutable in Settings. Off when reduced motion is set and the user has "quiet UI" on.

## 10. Haptics

- `navigator.vibrate(10)` on mic press and message sent. `navigator.vibrate([20, 40, 20])` on error. Skipped silently where unsupported.

## 11. Components (summary)

| Component | Folder | Notes |
|---|---|---|
| Orb | `components/orb/` | R3F, lazy-loaded; 2D fallback |
| Aura | `components/orb/` | CSS conic gradient |
| Message list | `components/chat/` | Motion `layout` |
| Thinking indicator / step chip | `components/chat/` | Shimmer and cross-fade |
| Remembered chip | `components/chat/` | Glowing, opens memory |
| Captions | `components/voice/` | Interim grey, final white, `aria-live="polite"` |
| Mode switcher | `components/ui/` | Segmented control; sliding pill via `layoutId` |
| Command palette | `components/ui/` | cmdk; ⌘K |
| Drawer | `components/ui/` | vaul on mobile |
| Toasts | `components/ui/` | sonner |
| Glass panel | `components/ui/` | Backdrop blur, inner border |

## 12. Accessibility checklist

- Keyboard reaches every control. Visible `--ring` focus state everywhere.
- Hit targets 44x44px minimum on touch.
- Streamed answers announced via one `aria-live="polite"` region, updated at sentence boundaries, not per token.
- Captions for all voice output.
- No information conveyed by colour alone.
- Motion obeys the preference hook everywhere; no `setInterval` animation outside the hook.
