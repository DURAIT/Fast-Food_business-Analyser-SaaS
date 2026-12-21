const TOKEN_KEY = "spicebooks_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function detailMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : "Check the form"))
      .join(" ");
  }
  return "Something went wrong";
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError(
      0,
      navigator.onLine ? "Could not reach the books" : "You’re offline. Connect to update the books.",
    );
  }
  const publicAuth =
    path.includes("/api/auth/login") ||
    path.includes("/api/auth/register") ||
    path.includes("/api/auth/password/forgot") ||
    path.includes("/api/auth/password/reset");
  if (response.status === 401 && !publicAuth) {
    setToken(null);
    if (!window.location.pathname.startsWith("/login")) window.location.assign("/login");
    throw new ApiError(401, "Please sign in again");
  }
  if (!response.ok) {
    let message = "Something went wrong";
    try {
      const data = (await response.json()) as { detail?: unknown };
      message = detailMessage(data.detail);
    } catch {
      message = response.statusText || message;
    }
    throw new ApiError(response.status, message);
  }
  const type = response.headers.get("content-type") || "";
  if (type.includes("text/csv") || type.includes("text/plain")) return (await response.text()) as T;
  return (await response.json()) as T;
}
