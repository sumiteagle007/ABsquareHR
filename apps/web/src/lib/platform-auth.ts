const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001/api/v1";

let platformAccessToken: string | null = null;

export function readPlatformAccessToken(): string | null {
  return platformAccessToken;
}

export function writePlatformAccessToken(token: string | null): void {
  platformAccessToken = token;
}

export async function refreshPlatformAccessToken(): Promise<string | null> {
  const res = await fetch(`${API_BASE}/platform/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    writePlatformAccessToken(null);
    return null;
  }
  const data = (await res.json()) as { access_token?: string | null };
  const next = data.access_token ?? null;
  writePlatformAccessToken(next);
  return next;
}

export async function platformFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null; _retried?: boolean } = {}
): Promise<T> {
  const { token, headers, _retried, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Content-Type") && rest.body) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  const bearer = token ?? platformAccessToken;
  if (bearer) {
    mergedHeaders.set("Authorization", `Bearer ${bearer}`);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
  });
  if (
    res.status === 401 &&
    !_retried &&
    !path.startsWith("/platform/auth/login") &&
    !path.startsWith("/platform/auth/forgot-password") &&
    !path.startsWith("/platform/auth/reset-password")
  ) {
    const next = await refreshPlatformAccessToken();
    if (next) {
      return platformFetch<T>(path, { ...options, token: next, _retried: true });
    }
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const parsed = (await res.json()) as { message?: string };
      if (parsed.message) message = parsed.message;
    } catch {
      // Keep the status text when the body is not JSON.
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
