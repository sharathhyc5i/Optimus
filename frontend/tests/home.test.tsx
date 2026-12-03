import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChatShell } from "@/components/chat/ChatShell";
import { useChatStore } from "@/stores/chat";
import { useSessionStore } from "@/stores/session";

function renderShell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ChatShell conversationId={null} />
    </QueryClientProvider>,
  );
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Home (new chat)", () => {
  beforeEach(() => {
    useChatStore.getState().reset();
    useSessionStore.getState().clear();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the empty state, composer and online API status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) return jsonResponse({ status: "ok" });
        if (url.includes("/auth/dev-session"))
          return jsonResponse({
            access_token: "t",
            user_id: "u",
            expires_in: 1,
            token_type: "bearer",
          });
        return jsonResponse({ items: [], next_cursor: null });
      }),
    );
    renderShell();
    expect(screen.getByRole("heading", { name: /what.s on your mind/i })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Message Optimus" })).toBeEnabled();
    await waitFor(() => expect(screen.getByTestId("api-status")).toHaveTextContent("Online"));
    await waitFor(() => expect(screen.getByText("No chats yet.")).toBeInTheDocument());
  });

  it("reports offline when the API cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network down")));
    renderShell();
    await waitFor(() => expect(screen.getByTestId("api-status")).toHaveTextContent("Offline"));
  });

  it("streams a reply into the conversation", async () => {
    const sse =
      'event: orb_state\ndata: {"turn_id":"t","seq":1,"state":"thinking"}\n\n' +
      'event: token\ndata: {"turn_id":"t","seq":2,"text":"Hello "}\n\n' +
      'event: token\ndata: {"turn_id":"t","seq":3,"text":"**there**"}\n\n' +
      'event: done\ndata: {"turn_id":"t","seq":4,"conversation_id":"c9","message_id":"m1","provider":"groq"}\n\n';
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/auth/dev-session"))
          return jsonResponse({
            access_token: "t",
            user_id: "u",
            expires_in: 1,
            token_type: "bearer",
          });
        if (url.includes("/chat/stream"))
          return new Response(sse, {
            status: 200,
            headers: { "Content-Type": "text/event-stream" },
          });
        if (url.endsWith("/health")) return jsonResponse({ status: "ok" });
        return jsonResponse({ items: [], next_cursor: null });
      }),
    );
    renderShell();
    const { default: userEvent } = await import("@testing-library/user-event");
    await userEvent.type(
      screen.getByRole("textbox", { name: "Message Optimus" }),
      "hi there{Enter}",
    );

    await waitFor(() => expect(useChatStore.getState().status).toBe("idle"));
    expect(screen.getByText("hi there")).toBeInTheDocument();
    expect(screen.getByText("there", { selector: "strong" })).toBeInTheDocument();
    expect(screen.getByText("Answered by groq")).toBeInTheDocument();
    expect(useChatStore.getState().conversationId).toBe("c9");
  });

  it("shows a friendly retry message when the server refuses with 429", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/auth/dev-session"))
          return jsonResponse({
            access_token: "t",
            user_id: "u",
            expires_in: 1,
            token_type: "bearer",
          });
        if (url.includes("/chat/stream")) return jsonResponse({ title: "Too many" }, 429);
        if (url.endsWith("/health")) return jsonResponse({ status: "ok" });
        return jsonResponse({ items: [], next_cursor: null });
      }),
    );
    renderShell();
    const { default: userEvent } = await import("@testing-library/user-event");
    await userEvent.type(screen.getByRole("textbox", { name: "Message Optimus" }), "again{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(/sending messages quickly/i);
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
