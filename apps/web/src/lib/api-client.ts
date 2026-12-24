export interface FieldError {
  field: string;
  message: string;
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly fieldErrors: FieldError[];
  readonly requestId?: string;

  constructor(params: {
    code: string;
    message: string;
    status: number;
    fieldErrors?: FieldError[];
    requestId?: string;
  }) {
    super(params.message);
    this.code = params.code;
    this.status = params.status;
    this.fieldErrors = params.fieldErrors ?? [];
    this.requestId = params.requestId;
  }
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const TOKEN_STORAGE_KEY = "absquarehr_access_token";

type TokenRefreshListener = (nextToken: string | null) => void;
let refreshListener: TokenRefreshListener | null = null;
let inflightRefresh: Promise<string | null> | null = null;

export function registerTokenRefreshListener(listener: TokenRefreshListener | null): void {
  refreshListener = listener;
}

async function tryRefreshAccessToken(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) {
        if (typeof window !== "undefined") {
          window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
        }
        refreshListener?.(null);
        return null;
      }
      const data = (await res.json()) as { access_token?: string | null };
      const next = data.access_token ?? null;
      if (next && typeof window !== "undefined") {
        window.sessionStorage.setItem(TOKEN_STORAGE_KEY, next);
      }
      refreshListener?.(next);
      return next;
    } catch {
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null; idempotencyKey?: string; _retried?: boolean } = {}
): Promise<T> {
  const { token, idempotencyKey, headers, _retried, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Content-Type") && rest.body) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }
  if (idempotencyKey) {
    mergedHeaders.set("Idempotency-Key", idempotencyKey);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
  });

  if (
    res.status === 401 &&
    !_retried &&
    token &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/mfa") &&
    !path.startsWith("/auth/forgot-password") &&
    !path.startsWith("/auth/reset-password")
  ) {
    const rotated = await tryRefreshAccessToken();
    if (rotated) {
      return apiFetch<T>(path, { ...options, token: rotated, _retried: true });
    }
  }

  if (!res.ok) {
    let parsed: {
      code?: string;
      message?: string;
      field_errors?: FieldError[];
      request_id?: string;
    } = {};
    try {
      parsed = await res.json();
    } catch {
      // ignore non-JSON errors
    }
    const baseMsg = parsed.message ?? `Request failed (${res.status})`;
    const fieldSummary =
      parsed.field_errors && parsed.field_errors.length > 0
        ? parsed.field_errors.map((fe) => `${fe.field}: ${fe.message}`).join(" • ")
        : "";
    throw new ApiError({
      code: parsed.code ?? "API_ERROR",
      message: fieldSummary ? `${baseMsg} (${fieldSummary})` : baseMsg,
      status: res.status,
      fieldErrors: parsed.field_errors,
      requestId: parsed.request_id,
    });
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
