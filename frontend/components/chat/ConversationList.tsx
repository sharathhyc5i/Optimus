"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { apiJson } from "@/lib/api";
import { ensureToken } from "@/lib/session";

interface ConversationSummary {
  id: string;
  title: string;
  updated_at: string;
}

interface ConversationPage {
  items: ConversationSummary[];
}

export function groupByDay(
  items: ConversationSummary[],
  now: Date = new Date(),
): { label: string; items: ConversationSummary[] }[] {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const dayMs = 86_400_000;
  const groups = new Map<string, ConversationSummary[]>();
  for (const item of items) {
    const time = new Date(item.updated_at).getTime();
    const label =
      time >= startOfToday ? "Today" : time >= startOfToday - dayMs ? "Yesterday" : "Earlier";
    groups.set(label, [...(groups.get(label) ?? []), item]);
  }
  return ["Today", "Yesterday", "Earlier"]
    .filter((label) => groups.has(label))
    .map((label) => ({ label, items: groups.get(label) ?? [] }));
}

export function ConversationList({ activeId }: { activeId: string | null }) {
  const query = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const token = await ensureToken();
      return apiJson<ConversationPage>("/api/v1/conversations?limit=50", { token });
    },
  });

  if (query.isPending) {
    return <p className="text-sm text-[var(--text-muted)]">Loading chats…</p>;
  }
  if (query.isError) {
    return <p className="text-sm text-[var(--text-muted)]">Chats are unavailable right now.</p>;
  }
  if (query.data.items.length === 0) {
    return <p className="text-sm text-[var(--text-muted)]">No chats yet.</p>;
  }

  return (
    <nav aria-label="Chat history" className="flex flex-col gap-4">
      {groupByDay(query.data.items).map((group) => (
        <div key={group.label} className="flex flex-col gap-1">
          <h2 className="px-2 text-xs font-medium uppercase tracking-wide text-[var(--text-faint)]">
            {group.label}
          </h2>
          <ul className="flex flex-col gap-0.5">
            {group.items.map((item) => (
              <li key={item.id}>
                <Link
                  href={`/chat/${item.id}`}
                  aria-current={item.id === activeId ? "page" : undefined}
                  className="block truncate rounded-[var(--radius-sm)] px-2 py-1.5 text-sm hover:bg-[var(--glass)] aria-[current=page]:bg-[var(--glass-strong)]"
                >
                  {item.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}
