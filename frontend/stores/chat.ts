"use client";

import { create } from "zustand";

import type { ChatEvent, OrbState } from "@/lib/chat-events";

export type ChatStatus = "idle" | "thinking" | "streaming" | "error";

export interface UiMessage {
  id: string;
  role: "user" | "assistant";
  /** Full text. For streaming assistant messages this is the joined tokens. */
  content: string;
  /** Individual token chunks, used to animate tokens in while streaming. */
  tokens: string[];
  provider?: string | null;
}

export interface ChatError {
  code: string;
  message: string;
  retryable: boolean;
}

export interface ChatState {
  conversationId: string | null;
  messages: UiMessage[];
  status: ChatStatus;
  orb: OrbState;
  error: ChatError | null;
  lastUserText: string | null;
  /** Text for the screen-reader live region, set once when a reply finishes. */
  announcement: string;
  startTurn: (text: string) => void;
  applyEvent: (event: ChatEvent) => void;
  loadConversation: (
    id: string,
    messages: {
      id: string;
      role: "user" | "assistant";
      content: string;
      provider: string | null;
    }[],
  ) => void;
  reset: () => void;
  markFailed: (message: string) => void;
}

export const initialChatState = {
  conversationId: null,
  messages: [],
  status: "idle" as ChatStatus,
  orb: "idle" as OrbState,
  error: null,
  lastUserText: null,
  announcement: "",
};

let localId = 0;
const nextLocalId = () => `local-${++localId}`;

export const useChatStore = create<ChatState>()((set) => ({
  ...initialChatState,
  startTurn: (text) =>
    set((state) => ({
      status: "thinking",
      orb: "thinking",
      error: null,
      announcement: "",
      lastUserText: text,
      messages: [
        ...state.messages,
        { id: nextLocalId(), role: "user", content: text, tokens: [] },
        { id: nextLocalId(), role: "assistant", content: "", tokens: [] },
      ],
    })),
  applyEvent: (event) => set((state) => reduceEvent(state, event)),
  loadConversation: (id, messages) =>
    set({
      conversationId: id,
      messages: messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        tokens: [],
        provider: m.provider,
      })),
      status: "idle",
      orb: "idle",
      error: null,
      lastUserText: null,
    }),
  reset: () => set({ ...initialChatState }),
  markFailed: (message) =>
    set({
      status: "error",
      orb: "error",
      error: { code: "client-error", message, retryable: true },
    }),
}));

/** Pure reducer: the same function is used by the store and the unit tests. */
export function reduceEvent(state: ChatState, event: ChatEvent): Partial<ChatState> {
  switch (event.event) {
    case "orb_state":
      return { orb: event.state, status: event.state === "thinking" ? "thinking" : state.status };
    case "token": {
      const messages = withLastAssistant(state.messages, (m) => ({
        ...m,
        tokens: [...m.tokens, event.text],
        content: m.content + event.text,
      }));
      return { messages, status: "streaming", orb: "speaking" };
    }
    case "done": {
      const messages = withLastAssistant(state.messages, (m) => ({
        ...m,
        id: event.message_id,
        provider: event.provider,
        tokens: [],
      }));
      const reply = messages.at(-1)?.content ?? "";
      return {
        messages,
        conversationId: event.conversation_id,
        status: "idle",
        orb: "idle",
        announcement: reply ? `Optimus replied: ${reply.slice(0, 300)}` : "",
      };
    }
    case "error": {
      const messages = dropEmptyAssistant(state.messages);
      return {
        messages,
        status: "error",
        orb: "error",
        error: { code: event.code, message: event.message, retryable: event.retryable },
      };
    }
  }
}

function withLastAssistant(
  messages: UiMessage[],
  update: (message: UiMessage) => UiMessage,
): UiMessage[] {
  const index = messages.map((m) => m.role).lastIndexOf("assistant");
  if (index === -1) return messages;
  return messages.map((m, i) => (i === index ? update(m) : m));
}

function dropEmptyAssistant(messages: UiMessage[]): UiMessage[] {
  const last = messages[messages.length - 1];
  return last && last.role === "assistant" && last.content === ""
    ? messages.slice(0, -1)
    : messages;
}
