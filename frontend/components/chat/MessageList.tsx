"use client";

import { motion } from "motion/react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useEffect, useRef } from "react";

import { ThinkingIndicator } from "@/components/chat/ThinkingIndicator";
import { useMotionPreference } from "@/hooks/useMotionPreference";
import type { ChatError, ChatStatus, UiMessage } from "@/stores/chat";
import { Button } from "@/components/ui/button";

export interface MessageListProps {
  messages: UiMessage[];
  status: ChatStatus;
  error: ChatError | null;
  onRetry: () => void;
}

export function MessageList({ messages, status, error, onRetry }: MessageListProps) {
  const motionPref = useMotionPreference();
  const endRef = useRef<HTMLDivElement>(null);
  const lastCount = useRef(0);

  useEffect(() => {
    if (messages.length === lastCount.current && status !== "streaming") return;
    lastCount.current = messages.length;
    endRef.current?.scrollIntoView({
      block: "end",
      behavior: motionPref === "reduced" ? "auto" : "smooth",
    });
  }, [messages, status, motionPref]);

  const lastIndex = messages.length - 1;

  return (
    <div
      role="log"
      aria-label="Conversation"
      aria-busy={status === "thinking" || status === "streaming"}
      className="flex flex-1 flex-col gap-4 overflow-y-auto px-1 py-4"
    >
      {messages.map((message, index) => {
        const isLast = index === lastIndex;
        const isStreaming = status === "streaming" && isLast && message.role === "assistant";
        const isThinking =
          status === "thinking" && isLast && message.role === "assistant" && message.content === "";
        if (message.role === "assistant" && message.content === "" && !isThinking) return null;

        return (
          <motion.article
            key={message.id}
            layout={motionPref === "full"}
            initial={motionPref === "full" ? { opacity: 0, y: 8 } : false}
            animate={{ opacity: 1, y: 0 }}
            transition={{ type: "spring", stiffness: 260, damping: 26 }}
            className={
              message.role === "user"
                ? "ml-auto max-w-[85%] rounded-[var(--radius-lg)] bg-[var(--accent)] px-4 py-2.5 text-[var(--accent-foreground)]"
                : "max-w-[90%] text-[length:var(--text-base,1rem)] leading-relaxed"
            }
            aria-label={message.role === "user" ? "You" : "Optimus"}
          >
            {message.role === "user" ? (
              <p className="whitespace-pre-wrap">{message.content}</p>
            ) : isThinking ? (
              <ThinkingIndicator />
            ) : isStreaming ? (
              <p className="whitespace-pre-wrap">
                {message.tokens.map((token, tokenIndex) => (
                  <span key={tokenIndex} className="token-in">
                    {token}
                  </span>
                ))}
              </p>
            ) : (
              <div className="prose-optimus">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
              </div>
            )}
            {message.role === "assistant" && message.provider && !isStreaming && (
              <p className="mt-1 text-xs text-[var(--text-faint)]">
                Answered by {message.provider}
              </p>
            )}
          </motion.article>
        );
      })}

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--glass-border)] bg-[var(--glass)] p-4"
        >
          <p className="text-sm text-[var(--danger)]">{error.message}</p>
          {error.retryable && (
            <Button variant="glass" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
