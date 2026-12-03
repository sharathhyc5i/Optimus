import { env } from "@/lib/env";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly title: string,
    readonly requestId: string | null,
  ) {
    super(title);
    this.name = "ApiError";
  }
}

export function apiUrl(path: string): string {
  return `${env.NEXT_PUBLIC_API_URL}${path}`;
}

/** Fetch JSON from the API. Throws ApiError with the problem title when the server refuses. */
export async function apiJson<T>(
  path: string,
  init: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token, headers, ...rest } = init;
  const response = await fetch(apiUrl(path), {
    ...rest,
    headers: {
      Accept: "application/json",
      ...(rest.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(headers as Record<string, string> | undefined),
    },
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}) as Record<string, unknown>);
    const title = typeof problem.title === "string" ? problem.title : "Request failed";
    throw new ApiError(response.status, title, response.headers.get("X-Request-ID"));
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
