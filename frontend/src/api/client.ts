export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown>;

  constructor(
    message: string,
    status: number,
    code = "api_error",
    details?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    let code = "http_error";
    let details: Record<string, unknown> | undefined;

    try {
      const payload = (await response.json()) as {
        error?: { code?: string; message?: string; details?: Record<string, unknown> };
        detail?: string;
      };
      if (payload.error?.message) {
        message = payload.error.message;
        code = payload.error.code || code;
        details = payload.error.details;
      } else if (typeof payload.detail === "string") {
        message = payload.detail;
      }
    } catch {
      // Fall back to HTTP status message if body is not JSON
    }

    throw new ApiError(message, response.status, code, details);
  }

  return (await response.json()) as T;
}

