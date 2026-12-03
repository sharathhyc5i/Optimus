"use client";

import { useId, useState, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";

const MAX_CHARS = 8000;

export interface ComposerProps {
  onSend: (text: string) => void;
  disabled?: boolean;
}

/** Enter sends. Shift+Enter inserts a newline. IME composition never sends. */
export function Composer({ onSend, disabled = false }: ComposerProps) {
  const [value, setValue] = useState("");
  const inputId = useId();
  const canSend = !disabled && value.trim().length > 0;

  const submit = () => {
    if (!canSend) return;
    onSend(value.trim());
    setValue("");
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-end gap-2 rounded-[var(--radius-lg)] border border-[var(--glass-border)] bg-[var(--glass)] p-2 shadow-[var(--shadow-2)] backdrop-blur-xl"
    >
      <label htmlFor={inputId} className="sr-only">
        Message Optimus
      </label>
      <textarea
        id={inputId}
        name="message"
        rows={1}
        maxLength={MAX_CHARS}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder="Ask anything, or just say hello"
        className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 text-[length:var(--text-base,1rem)] leading-relaxed outline-none placeholder:text-[var(--text-faint)] disabled:opacity-60"
      />
      <Button type="submit" disabled={!canSend} aria-label="Send message">
        Send
      </Button>
    </form>
  );
}
