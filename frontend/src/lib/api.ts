/**
 * Thin client for the Al Ramsa API. Requests go to same-origin `/api/*`, which Next.js
 * rewrites to the FastAPI backend. Auth uses an httpOnly session cookie; mutating
 * requests echo the CSRF cookie in the `X-CSRF-Token` header (double-submit).
 */

export class ApiError extends Error {
  status: number;
  fields: Record<string, string>;
  constructor(status: number, message: string, fields: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

function csrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const m = document.cookie.match(/(?:^|;\s*)aeai_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : null;
}

type Detail = string | { field?: string; message?: string; msg?: string; loc?: string[] }[] | string[];

function parseDetail(detail: Detail | undefined, fallback: string): { message: string; fields: Record<string, string> } {
  if (!detail) return { message: fallback, fields: {} };
  if (typeof detail === "string") return { message: detail, fields: {} };
  const fields: Record<string, string> = {};
  const messages: string[] = [];
  for (const d of detail) {
    if (typeof d === "string") {
      messages.push(d);
      continue;
    }
    const field = d.field ?? d.loc?.slice(1).join(".") ?? "";
    const msg = d.message ?? d.msg ?? "Invalid value";
    if (field) fields[field] = msg;
    messages.push(field ? `${field}: ${msg}` : msg);
  }
  return { message: messages[0] ?? fallback, fields };
}

async function request<T>(method: string, path: string, body?: unknown, isForm = false): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    const token = csrfToken();
    if (token) headers["X-CSRF-Token"] = token;
  }
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Can't reach Al Ramsa right now. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: unknown = undefined;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    data = undefined;
  }
  if (!res.ok) {
    const { message, fields } = parseDetail((data as { detail?: Detail })?.detail, `Request failed (${res.status})`);
    throw new ApiError(res.status, res.status >= 500 ? "Something went wrong on our side. Please try again." : message, fields);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
  upload: <T>(path: string, form: FormData) => request<T>("POST", path, form, true),
};
