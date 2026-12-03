"use client";

import { useApiHealth } from "@/hooks/useApiHealth";

const LABEL = {
  checking: "Connecting…",
  online: "Online",
  offline: "Offline",
} as const;

export function ApiStatus() {
  const health = useApiHealth();
  return (
    <p
      data-testid="api-status"
      role="status"
      className="flex items-center gap-2 text-xs text-[var(--text-muted)]"
    >
      <span
        aria-hidden="true"
        className={
          health === "online"
            ? "size-2 rounded-full bg-[var(--accent)]"
            : health === "offline"
              ? "size-2 rounded-full bg-[var(--danger)]"
              : "size-2 rounded-full bg-[var(--text-faint)]"
        }
      />
      {LABEL[health]}
    </p>
  );
}
