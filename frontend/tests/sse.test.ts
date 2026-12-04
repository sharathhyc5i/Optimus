import { describe, expect, it } from "vitest";

import { createSseParser, type SseMessage } from "@/lib/sse";

function collect(chunks: string[]): SseMessage[] {
  const out: SseMessage[] = [];
  const parser = createSseParser((m) => out.push(m));
  for (const chunk of chunks) parser.push(chunk);
  parser.end();
  return out;
}

describe("createSseParser", () => {
  it("parses named events with JSON data", () => {
    const events = collect(['event: token\ndata: {"text":"hi"}\n\n']);
    expect(events).toEqual([{ event: "token", data: '{"text":"hi"}' }]);
  });

  it("reassembles events split across arbitrary chunk boundaries", () => {
    const whole = 'event: done\ndata: {"seq":6}\n\nevent: token\ndata: {"text":"ok"}\n\n';
    const chunks = whole.split("");
    expect(collect(chunks)).toEqual([
      { event: "done", data: '{"seq":6}' },
      { event: "token", data: '{"text":"ok"}' },
    ]);
  });

  it("accepts CRLF line endings", () => {
    expect(collect(["event: orb_state\r\ndata: {}\r\n\r\n"])).toEqual([
      { event: "orb_state", data: "{}" },
    ]);
  });

  it("ignores comments and blocks without data", () => {
    const events = collect([": keep-alive\n\nevent: empty\n\nevent: token\ndata: x\n\n"]);
    expect(events).toEqual([{ event: "token", data: "x" }]);
  });

  it("joins multi-line data fields with newlines", () => {
    expect(collect(["data: a\ndata: b\n\n"])).toEqual([{ event: "message", data: "a\nb" }]);
  });

  it("flushes a final event that is not followed by a blank line", () => {
    expect(collect(["event: done\ndata: {}"])).toEqual([{ event: "done", data: "{}" }]);
  });
});
