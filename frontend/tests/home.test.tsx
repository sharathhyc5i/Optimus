import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import HomePage from "@/app/page";

describe("HomePage", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows online when the API health check succeeds", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 200 })));
    render(<HomePage />);
    await waitFor(() => expect(screen.getByTestId("api-status")).toHaveTextContent("Online"));
  });

  it("shows offline with guidance when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network down")));
    render(<HomePage />);
    await waitFor(() => expect(screen.getByTestId("api-status")).toHaveTextContent("Offline"));
  });
});
