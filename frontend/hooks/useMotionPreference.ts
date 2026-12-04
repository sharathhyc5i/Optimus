"use client";

import { useSyncExternalStore } from "react";

export type MotionPreference = "full" | "reduced";

const QUERY = "(prefers-reduced-motion: reduce)";

function subscribe(onChange: () => void): () => void {
  const mql = window.matchMedia(QUERY);
  mql.addEventListener("change", onChange);
  return () => mql.removeEventListener("change", onChange);
}

function getSnapshot(): MotionPreference {
  return window.matchMedia(QUERY).matches ? "reduced" : "full";
}

function getServerSnapshot(): MotionPreference {
  return "full";
}

/**
 * The single source of truth for motion. Every animation in the app reads this
 * hook so that reduced-motion users get calm alternatives everywhere.
 */
export function useMotionPreference(): MotionPreference {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
