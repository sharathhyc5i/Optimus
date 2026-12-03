"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import { apiUrl, ApiError } from "@/lib/api";
import { parseChatEvent } from "@/lib/chat-events";
import { ensureToken } from "@/lib/session";
import { readSse } from "@/lib/sse";
import { useChatStore } from "@/stores/chat";
import { useSessionStore } from "@/stores/session";

const BUSY_STATUSES = new Set(["thinking", "streaming"]);

/**
 * Sends one user message and applies the SSE event stream to the chat store.
 * The stream is read with fetch because EventSource cannot POST or send auth headers.
 */
export function useChatStream() {
  const queryClient = useQueryClient();

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || BUSY_STATUSES.has(useChatStore.getState().status)) return;
      const store = useChatStore.getState();
      const startedWithoutConversation = store.conversationId === null;
      store.startTurn(trimmed);

      try {
        const token = await ensureToken();
        const conversationId = useChatStore.getState().conversationId;
        const response = await fetch(apiUrl("/api/v1/chat/stream"), {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "text/event-stream",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            message: trimmed,
            conversation_id: conversationId ?? undefined,
            input_source: "text",
          }),
        });

        if (response.status === 401) {
          useSessionStore.getState().clear();
          throw new ApiError(401, "Your session expired. Send the message again.", null);
        }
        if (response.status === 429) {
          throw new ApiError(
            429,
            "You're sending messages quickly. Wait a moment, then retry.",
            null,
          );
        }
        if (!response.ok || !response.body) {
          throw new ApiError(response.status, "Optimus couldn't start the reply.", null);
        }

        let finished = false;
        await readSse(response.body, (message) => {
          const event = parseChatEvent(message.event, message.data);
          if (!event) return;
          if (event.event === "done" || event.event === "error") finished = true;
          useChatStore.getState().applyEvent(event);
        });

        if (!finished) {
          useChatStore.getState().markFailed("The connection dropped before the reply finished.");
          return;
        }
        const finalState = useChatStore.getState();
        if (
          startedWithoutConversation &&
          finalState.conversationId &&
          finalState.status === "idle"
        ) {
          window.history.replaceState(null, "", `/chat/${finalState.conversationId}`);
        }
        void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      } catch (error) {
        const message =
          error instanceof ApiError
            ? error.message || error.title
            : "Check your connection and try again.";
        useChatStore.getState().markFailed(message);
      }
    },
    [queryClient],
  );

  return { send };
}
