import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { useMotionPreference } from "@/hooks/useMotionPreference";

import { stubMatchMedia } from "./setup";

describe("useMotionPreference", () => {
  it("returns full motion when the user has no preference", () => {
    stubMatchMedia(false);
    const { result } = renderHook(() => useMotionPreference());
    expect(result.current).toBe("full");
  });

  it("returns reduced motion when the OS asks for less motion", () => {
    stubMatchMedia(true);
    const { result } = renderHook(() => useMotionPreference());
    expect(result.current).toBe("reduced");
  });
});
