"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiStatus } from "@/components/chat/ApiStatus";
import { Composer } from "@/components/chat/Composer";
import { ConversationList } from "@/components/chat/ConversationList";
import { MessageList } from "@/components/chat/MessageList";
import { useChatStream } from "@/hooks/useChatStream";
import { apiJson, ApiError } from "@/lib/api";
import { ensureToken } from "@/lib/session";
import { useChatStore } from "@/stores/chat";

interface ConversationDetail {
  id: string;
  title: string;
  messages: {
    id: string;
    role: "user" | "assistant";
    content: string;
    provider: string | null;
  }[];
}

interface LoadFailure {
  id: string;
  message: string;
}

export function ChatShell({ conversationId }: { conversationId: string | null }) {
  const { send } = useChatStream();
  const messages = useChatStore((s) => s.messages);
  const status = useChatStore((s) => s.status);
  const error = useChatStore((s) => s.error);
  const lastUserText = useChatStore((s) => s.lastUserText);
  const announcement = useChatStore((s) => s.announcement);
  const activeId = useChatStore((s) => s.conversationId) ?? conversationId;
  // Keyed by conversation id so a stale failure never shows on a different chat.
  const [loadFailure, setLoadFailure] = useState<LoadFailure | null>(null);

  // Open an existing conversation, or start clean when the user is on "/".
  useEffect(() => {
    if (conversationId === null) {
      if (useChatStore.getState().conversationId !== null) useChatStore.getState().reset();
      return;
    }
    if (useChatStore.getState().conversationId === conversationId) return;
    let cancelled = false;
    (async () => {
      try {
        const token = await ensureToken();
        const detail = await apiJson<ConversationDetail>(
          `/api/v1/conversations/${conversationId}`,
          { token },
        );
        if (!cancelled) useChatStore.getState().loadConversation(detail.id, detail.messages);
      } catch (err) {
        if (cancelled) return;
        setLoadFailure({
          id: conversationId,
          message:
            err instanceof ApiError && err.status === 404
              ? "That chat doesn't exist or was deleted."
              : "Couldn't open this chat. Check your connection.",
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conversationId]);

  const busy = status === "thinking" || status === "streaming";

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-6xl gap-6 px-4 py-4 md:px-6">
      <aside aria-label="Sidebar" className="hidden w-64 shrink-0 flex-col gap-6 md:flex">
        <Link
          href="/"
          className="rounded-[var(--radius-md)] border border-[var(--glass-border)] bg-[var(--glass)] px-3 py-2 text-sm font-medium hover:bg-[var(--glass-strong)]"
        >
          New chat
        </Link>
        <ConversationList activeId={activeId} />
      </aside>

      <main className="flex min-h-[calc(100dvh-2rem)] min-w-0 flex-1 flex-col gap-4">
        <header className="flex items-center justify-between gap-4">
          <h1 className="font-[family-name:var(--font-display)] text-xl font-bold">Optimus</h1>
          <ApiStatus />
        </header>

        {loadFailure && loadFailure.id === conversationId ? (
          <p role="alert" className="text-sm text-[var(--danger)]">
            {loadFailure.message}
          </p>
        ) : messages.length === 0 ? (
          <section className="flex flex-1 flex-col justify-center gap-3 py-12">
            <h2 className="font-[family-name:var(--font-display)] text-[length:var(--text-display,2.5rem)] font-bold leading-tight">
              What&apos;s on your mind?
            </h2>
            <p className="text-[var(--text-muted)]">
              I can think something through with you, review an idea, or plan your day.
            </p>
          </section>
        ) : (
          <MessageList
            messages={messages}
            status={status}
            error={error}
            onRetry={() => {
              if (lastUserText) void send(lastUserText);
            }}
          />
        )}

        <div className="sticky bottom-0 pb-2">
          <Composer onSend={(text) => void send(text)} disabled={busy} />
          <p className="mt-2 text-center text-xs text-[var(--text-faint)]">
            Optimus is an AI and can make mistakes. Check important facts.
          </p>
        </div>
        <p className="sr-only" aria-live="polite">
          {announcement}
        </p>
      </main>
    </div>
  );
}
