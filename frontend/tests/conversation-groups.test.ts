import { describe, expect, it } from "vitest";

import { groupByDay } from "@/components/chat/ConversationList";

describe("groupByDay", () => {
  const now = new Date(2026, 11, 3, 15, 0, 0);
  const at = (d: Date) => d.toISOString();

  it("groups conversations into Today, Yesterday and Earlier in order", () => {
    const groups = groupByDay(
      [
        { id: "old", title: "a", updated_at: at(new Date(2026, 0, 1)) },
        { id: "today", title: "b", updated_at: at(new Date(2026, 11, 3, 9)) },
        { id: "yesterday", title: "c", updated_at: at(new Date(2026, 11, 2, 22)) },
      ],
      now,
    );
    expect(groups.map((g) => g.label)).toEqual(["Today", "Yesterday", "Earlier"]);
    expect(groups[0].items.map((i) => i.id)).toEqual(["today"]);
  });

  it("omits empty groups", () => {
    expect(groupByDay([], now)).toEqual([]);
  });
});
