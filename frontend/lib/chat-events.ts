/** Typed view of the SSE event contract in docs/API.md (Phase 2 subset). */

export type OrbState = "idle" | "listening" | "thinking" | "speaking" | "interrupted" | "error";

export type ChatEvent =
  | { event: "orb_state"; turn_id: string; seq: number; state: OrbState }
  | { event: "token"; turn_id: string; seq: number; text: string }
  | {
      event: "done";
      turn_id: string;
      seq: number;
      conversation_id: string;
      message_id: string;
      provider: string | null;
    }
  | {
      event: "error";
      turn_id: string;
      seq: number;
      code: string;
      message: string;
      retryable: boolean;
    };

export function parseChatEvent(name: string, data: string): ChatEvent | null {
  let payload: Record<string, unknown>;
  try {
    payload = JSON.parse(data) as Record<string, unknown>;
  } catch {
    return null;
  }
  // Unknown event names are ignored so the client tolerates additive server changes.
  switch (name) {
    case "orb_state":
      return typeof payload.state === "string"
        ? ({ ...base(name, payload), state: payload.state } as ChatEvent)
        : null;
    case "token":
      return typeof payload.text === "string"
        ? ({ ...base(name, payload), text: payload.text } as ChatEvent)
        : null;
    case "done":
      return typeof payload.conversation_id === "string" && typeof payload.message_id === "string"
        ? ({
            ...base(name, payload),
            conversation_id: payload.conversation_id,
            message_id: payload.message_id,
            provider: typeof payload.provider === "string" ? payload.provider : null,
          } as ChatEvent)
        : null;
    case "error":
      return typeof payload.code === "string"
        ? ({
            ...base(name, payload),
            code: payload.code,
            message: String(payload.message ?? "Something went wrong."),
            retryable: payload.retryable === true,
          } as ChatEvent)
        : null;
    default:
      return null;
  }
}

function base(event: string, payload: Record<string, unknown>) {
  return {
    event,
    turn_id: String(payload.turn_id ?? ""),
    seq: Number(payload.seq ?? 0),
  };
}
