import { beforeEach, describe, expect, it } from "vitest";

import { parseChatEvent } from "@/lib/chat-events";
import { initialChatState, reduceEvent, useChatStore, type ChatState } from "@/stores/chat";

const base = (overrides: Partial<ChatState> = {}): ChatState =>
  ({ ...initialChatState, ...useChatStore.getState(), ...overrides }) as ChatState;

describe("parseChatEvent", () => {
  it("parses token events and ignores unknown names", () => {
    expect(parseChatEvent("token", '{"turn_id":"t","seq":2,"text":"Hi"}')).toMatchObject({
      event: "token",
      text: "Hi",
      seq: 2,
    });
    expect(parseChatEvent("memory_recalled", "{}")).toBeNull();
  });

  it("rejects malformed JSON and payloads missing required fields", () => {
    expect(parseChatEvent("token", "{not json")).toBeNull();
    expect(parseChatEvent("done", '{"turn_id":"t"}')).toBeNull();
  });
});

describe("chat store", () => {
  beforeEach(() => useChatStore.getState().reset());

  it("starts a turn with a user message and an empty assistant placeholder", () => {
    useChatStore.getState().startTurn("hello");
    const { messages, status } = useChatStore.getState();
    expect(status).toBe("thinking");
    expect(messages.map((m) => [m.role, m.content])).toEqual([
      ["user", "hello"],
      ["assistant", ""],
    ]);
  });

  it("accumulates tokens into the last assistant message", () => {
    useChatStore.getState().startTurn("hi");
    const apply = useChatStore.getState().applyEvent;
    apply(parseChatEvent("token", '{"turn_id":"t","seq":1,"text":"Hel"}')!);
    apply(parseChatEvent("token", '{"turn_id":"t","seq":2,"text":"lo"}')!);
    const state = useChatStore.getState();
    expect(state.status).toBe("streaming");
    expect(state.messages.at(-1)).toMatchObject({ content: "Hello", tokens: ["Hel", "lo"] });
  });

  it("finalises on done: adopts the server id, provider and conversation", () => {
    useChatStore.getState().startTurn("hi");
    useChatStore.getState().applyEvent(parseChatEvent("token", '{"text":"Yo"}')!);
    useChatStore
      .getState()
      .applyEvent(
        parseChatEvent(
          "done",
          '{"turn_id":"t","seq":3,"conversation_id":"c1","message_id":"m9","provider":"groq"}',
        )!,
      );
    const state = useChatStore.getState();
    expect(state.status).toBe("idle");
    expect(state.conversationId).toBe("c1");
    expect(state.messages.at(-1)).toMatchObject({ id: "m9", provider: "groq", tokens: [] });
  });

  it("removes the empty placeholder and shows the error on failure", () => {
    useChatStore.getState().startTurn("hi");
    useChatStore
      .getState()
      .applyEvent(
        parseChatEvent(
          "error",
          '{"code":"all-providers-failed","message":"busy","retryable":true}',
        )!,
      );
    const state = useChatStore.getState();
    expect(state.status).toBe("error");
    expect(state.messages.map((m) => m.role)).toEqual(["user"]);
    expect(state.error).toEqual({ code: "all-providers-failed", message: "busy", retryable: true });
  });

  it("reducer is pure: it does not mutate the previous state", () => {
    const before = base({
      messages: [{ id: "a", role: "assistant", content: "x", tokens: ["x"] }],
    });
    const snapshot = JSON.stringify(before.messages);
    reduceEvent(before, parseChatEvent("token", '{"text":"y"}')!);
    expect(JSON.stringify(before.messages)).toBe(snapshot);
  });

  it("loads an existing conversation without leftover state", () => {
    useChatStore.getState().startTurn("old");
    useChatStore.getState().loadConversation("c2", [
      { id: "u1", role: "user", content: "question", provider: null },
      { id: "a1", role: "assistant", content: "answer", provider: "gemini" },
    ]);
    const state = useChatStore.getState();
    expect(state.conversationId).toBe("c2");
    expect(state.messages).toHaveLength(2);
    expect(state.status).toBe("idle");
    expect(state.error).toBeNull();
  });
});
