"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

/**
 * Holds the access token for this browser. Persisted in localStorage, which is acceptable
 * for a per-viewer convenience token in Phase 2. Production sign-in moves to the auth
 * provider's SDK (Phase 7 decision, see docs/DEPLOYMENT.md). Storage failures (private
 * mode, blocked storage) fall back to memory and never break the app.
 */
interface SessionState {
  token: string | null;
  userId: string | null;
  setSession: (token: string, userId: string) => void;
  clear: () => void;
}

const safeStorage = {
  getItem: (name: string) => {
    try {
      return window.localStorage.getItem(name);
    } catch {
      return null;
    }
  },
  setItem: (name: string, value: string) => {
    try {
      window.localStorage.setItem(name, value);
    } catch {
      /* storage unavailable: keep the token in memory only */
    }
  },
  removeItem: (name: string) => {
    try {
      window.localStorage.removeItem(name);
    } catch {
      /* ignore */
    }
  },
};

export const useSessionStore = create<SessionState>()(
  persist(
    (set) => ({
      token: null,
      userId: null,
      setSession: (token, userId) => set({ token, userId }),
      clear: () => set({ token: null, userId: null }),
    }),
    {
      name: "optimus-session",
      storage: createJSONStorage(() => safeStorage),
      partialize: (state) => ({ token: state.token, userId: state.userId }),
    },
  ),
);
