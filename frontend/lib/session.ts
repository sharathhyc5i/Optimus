import { apiJson } from "@/lib/api";
import { useSessionStore } from "@/stores/session";

interface DevSession {
  access_token: string;
  user_id: string;
}

/** Returns a valid token, creating a local session on first use. */
export async function ensureToken(): Promise<string> {
  const existing = useSessionStore.getState().token;
  if (existing) return existing;
  const session = await apiJson<DevSession>("/api/v1/auth/dev-session", { method: "POST" });
  useSessionStore.getState().setSession(session.access_token, session.user_id);
  return session.access_token;
}
