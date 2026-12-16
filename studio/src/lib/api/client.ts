import createClient from "openapi-fetch";
import type { paths } from "./schema";

/** The body of every error response of the API. */
interface ErrorBody {
  message: string;
  path: string | null;
  field: string | null;
  details: string | null;
}

/**
 * An error of an API call: an error response of the server, or no response at
 * all (`status` 0).
 */
export class ApiError extends Error {
  readonly status: number;
  /** File or folder the error is about. */
  readonly path: string | null;
  /** Request field the error is about. */
  readonly field: string | null;
  /** Exception text of an unexpected error; show it behind a toggle. */
  readonly details: string | null;

  constructor(status: number, body: Partial<ErrorBody> & { message: string }) {
    super(body.message);
    this.name = "ApiError";
    this.status = status;
    this.path = body.path ?? null;
    this.field = body.field ?? null;
    this.details = body.details ?? null;
  }
}

function isErrorBody(value: unknown): value is { error: ErrorBody } {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const error = (value as { error: unknown }).error;
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as { message?: unknown }).message === "string"
  );
}

/**
 * Turns the result of a call into its data, or throws an `ApiError`.
 *
 * Wrap every call: `unwrap(await api.GET("/api/health"))`.
 */
export function unwrap<D>(result: {
  data?: D;
  error?: unknown;
  response: Response;
}): D {
  if (result.error !== undefined || !result.response.ok) {
    const { status, statusText } = result.response;
    throw isErrorBody(result.error)
      ? new ApiError(status, result.error.error)
      : new ApiError(status, {
          message: `The server answered ${status} ${statusText}.`.trim(),
        });
  }
  return result.data as D;
}

export interface ApiOptions {
  baseUrl?: string;
  fetch?: typeof fetch;
}

/**
 * The typed client of the studio API. A request that gets no response (the
 * server is down) rejects with an `ApiError` of status 0.
 */
export function createApi({ baseUrl = "", fetch: fetchImpl }: ApiOptions = {}) {
  return createClient<paths>({
    baseUrl,
    fetch: async (request) => {
      try {
        return await (fetchImpl ?? fetch)(request);
      } catch {
        throw new ApiError(0, {
          message: "Cannot reach the studio server. Is it still running?",
        });
      }
    },
  });
}

export const api = createApi();
