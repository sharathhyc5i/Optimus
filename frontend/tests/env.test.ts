import { describe, expect, it } from "vitest";

import { parsePublicEnv } from "@/lib/env";

describe("parsePublicEnv", () => {
  it("applies safe defaults when variables are missing", () => {
    const env = parsePublicEnv({});
    expect(env.NEXT_PUBLIC_API_URL).toBe("http://localhost:8000");
    expect(env.NEXT_PUBLIC_FEATURE_REALTIME_VOICE).toBe(false);
  });

  it("parses the realtime voice flag as a boolean", () => {
    expect(
      parsePublicEnv({ NEXT_PUBLIC_FEATURE_REALTIME_VOICE: "true" })
        .NEXT_PUBLIC_FEATURE_REALTIME_VOICE,
    ).toBe(true);
  });

  it("rejects an API URL that is not a valid URL", () => {
    expect(() => parsePublicEnv({ NEXT_PUBLIC_API_URL: "not a url" })).toThrow(
      /Invalid public environment/,
    );
  });
});
