export function getApiBaseUrl(): string {
  // In the browser, use NEXT_PUBLIC_API_URL if explicitly set (e.g. separate local dev server),
  // otherwise use same-origin relative `/api/...` so Vercel Services rewrites route to `backend`.
  if (typeof window !== "undefined") {
    return (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");
  }
  // On the server (SSR / Route Handlers), prefer the Vercel service binding BACKEND_URL.
  return (
    process.env.BACKEND_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://localhost:8000"
  ).replace(/\/+$/, "");
}

export const API_BASE_URL = getApiBaseUrl();

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

let refreshPromise: Promise<boolean> | null = null;

async function attemptRefresh(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE_URL}/api/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then((res) => res.ok)
      .catch(() => false)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { skipAuthRefresh?: boolean } = {}
): Promise<T> {
  const { skipAuthRefresh, headers, body, ...rest } = options;
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;

  const finalHeaders: HeadersInit = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(headers || {}),
  };

  const doRequest = () =>
    fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      body,
      headers: finalHeaders,
      credentials: "include",
      cache: "no-store",
    });

  let res = await doRequest();

  if (
    res.status === 401 &&
    !skipAuthRefresh &&
    !path.startsWith("/api/auth/login") &&
    !path.startsWith("/api/auth/refresh") &&
    !path.startsWith("/api/auth/register")
  ) {
    const refreshed = await attemptRefresh();
    if (refreshed) {
      res = await doRequest();
    }
  }

  let data: any = null;
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  } else {
    try {
      data = await res.text();
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") {
        msg = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        msg = data.detail.map((d: any) => d.msg || String(d)).join("; ");
      } else if (typeof data.message === "string") {
        msg = data.message;
      }
    }
    throw new ApiError(msg, res.status, data);
  }

  return data as T;
}
