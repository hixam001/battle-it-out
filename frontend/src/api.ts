let csrf = "";

export function setCsrfToken(token: string) {
  csrf = token;
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly requestId: string | null,
    public readonly code: string | null,
    public readonly details: Record<string, unknown>,
  ) {
    super(requestId ? `${message} Request ID ${requestId}.` : message);
  }
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!headers.has("X-CSRFToken")) headers.set("X-CSRFToken", csrf);
  const response = await fetch("/api/v1" + path, {
    ...init,
    credentials: "same-origin",
    headers,
  });
  const type = response.headers.get("content-type") || "";
  let body = null;
  if (type.includes("json")) {
    try {
      body = await response.json();
    } catch (error) {
      if (response.ok || init.signal?.aborted) throw error;
    }
  }
  if (!response.ok) {
    const error = body?.error;
    const requestId = response.headers.get("X-Request-ID") || error?.request_id;
    const fallback = response.status === 403
      ? "This action needs current access. Sign in again if your session expired."
      : `Request failed (${response.status}).`;
    throw new ApiError(
      response.status,
      typeof error?.message === "string" && error.message ? error.message : fallback,
      typeof requestId === "string" && /^req_[0-9a-f]{32}$/.test(requestId) ? requestId : null,
      typeof error?.code === "string" ? error.code : null,
      error?.details && typeof error.details === "object" && !Array.isArray(error.details) ? error.details : {},
    );
  }
  return body;
}

const LIST_PAGE = 200;

/** Read every page of a `limit`/`offset` list, for screens that need the whole list. */
export async function listAll<T extends { items: unknown[] }>(
  path: string, init: RequestInit = {}, checkPage?: (first: T, page: T) => void,
): Promise<T> {
  let first: T | undefined;
  const items: T["items"] = [];
  let offset: number | null = 0;
  while (offset !== null) {
    const joiner = path.includes("?") ? "&" : "?";
    const page: T & { next_offset?: number | null } = await api(`${path}${joiner}limit=${LIST_PAGE}&offset=${offset}`, init);
    if (first) checkPage?.(first, page);
    first ??= page;
    items.push(...page.items);
    const next: number | null = page.next_offset ?? null;
    if (next !== null && next <= offset) throw new Error("The list did not advance to its next page.");
    offset = next;
  }
  return { ...first, items } as T;
}
