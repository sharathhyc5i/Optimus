"use client";

import { useQuery } from "@tanstack/react-query";

import { apiUrl } from "@/lib/api";

export type ApiHealth = "checking" | "online" | "offline";

export function useApiHealth(): ApiHealth {
  const query = useQuery({
    queryKey: ["health"],
    queryFn: async () => {
      const response = await fetch(apiUrl("/health"));
      if (!response.ok) throw new Error("unhealthy");
      return true;
    },
    retry: false,
    refetchInterval: 30_000,
  });
  if (query.isPending) return "checking";
  return query.isSuccess ? "online" : "offline";
}
