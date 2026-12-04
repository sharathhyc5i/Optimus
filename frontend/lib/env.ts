import { z } from "zod";

/**
 * Public, browser-safe configuration. Only NEXT_PUBLIC_* values are readable here.
 * Never place secrets in this file; they belong on the backend.
 */
const envSchema = z.object({
  NEXT_PUBLIC_API_URL: z.url().default("http://localhost:8000"),
  NEXT_PUBLIC_FEATURE_REALTIME_VOICE: z
    .enum(["true", "false"])
    .default("false")
    .transform((value) => value === "true"),
  NEXT_PUBLIC_SENTRY_DSN: z.string().optional(),
});

export type PublicEnv = z.infer<typeof envSchema>;

export function parsePublicEnv(source: Record<string, string | undefined>): PublicEnv {
  const result = envSchema.safeParse({
    NEXT_PUBLIC_API_URL: source.NEXT_PUBLIC_API_URL || undefined,
    NEXT_PUBLIC_FEATURE_REALTIME_VOICE: source.NEXT_PUBLIC_FEATURE_REALTIME_VOICE || undefined,
    NEXT_PUBLIC_SENTRY_DSN: source.NEXT_PUBLIC_SENTRY_DSN || undefined,
  });
  if (!result.success) {
    throw new Error(`Invalid public environment: ${result.error.message}`);
  }
  return result.data;
}

export const env: PublicEnv = parsePublicEnv({
  NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL,
  NEXT_PUBLIC_FEATURE_REALTIME_VOICE: process.env.NEXT_PUBLIC_FEATURE_REALTIME_VOICE,
  NEXT_PUBLIC_SENTRY_DSN: process.env.NEXT_PUBLIC_SENTRY_DSN,
});
