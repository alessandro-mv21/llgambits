import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

/** The body of every error response of the API, as the server describes it. */
export type ErrorResponse = components["schemas"]["ErrorResponse"];

/**
 * An error of an API call: an error response of the server, or a call that
 * got no usable response (`status` 0).
 */
export class ApiError extends Error {
  readonly status: number;
  /** File or folder the error is about. */
  readonly path: string | null;
  /** Request field the error is about. */
  readonly field: string | null;
  /** Exception text of an unexpected error; show it behind a toggle. */
  readonly details: string | null;

  constructor(
    status: number,
    body: Partial<ErrorResponse["error"]> & { message: string },
  ) {
    super(body.message);
    this.name = "ApiError";
    this.status = status;
    this.path = body.path ?? null;
    this.field = body.field ?? null;
    this.details = body.details ?? null;
  }
}

// An answer that is not from the studio (a proxy's 502, say) may not have the
// documented shape, so the type is checked at run time.
function isErrorResponse(value: unknown): value is ErrorResponse {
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

function isAbort(error: unknown): boolean {
  return error instanceof Error && error.name === "AbortError";
}

/**
 * Awaits a call of the client and returns its data, or throws an `ApiError`.
 *
 * Wrap every call: `await unwrap(api.GET("/api/health"))`. An error response
 * becomes an `ApiError` with the server's message; so does anything else that
 * goes wrong (the server is down, the answer is not valid JSON). Only an
 * `AbortError`, from a request the caller aborted, passes through unchanged.
 */
export async function unwrap<D>(
  call: Promise<{ data?: D; error?: unknown; response: Response }>,
): Promise<D> {
  let result;
  try {
    result = await call;
  } catch (error) {
    if (error instanceof ApiError || isAbort(error)) throw error;
    if (error instanceof SyntaxError) {
      throw new ApiError(0, {
        message: "The studio server sent an answer that is not valid JSON.",
      });
    }
    throw new ApiError(0, {
      message: "Cannot reach the studio server. Is it still running?",
      details: error instanceof Error ? error.message : String(error),
    });
  }
  if (result.error !== undefined || !result.response.ok) {
    const { status, statusText } = result.response;
    throw isErrorResponse(result.error)
      ? new ApiError(status, result.error.error)
      : new ApiError(status, {
          message: `The server answered ${status} ${statusText}.`.trim(),
        });
  }
  return result.data as D;
}

/**
 * The error as an `ApiError`, for code that catches what `unwrap` threw: any
 * other error, which should not happen, becomes an `ApiError` with status 0.
 */
export function asApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError(0, {
        message: error instanceof Error ? error.message : String(error),
      });
}

export interface ApiOptions {
  baseUrl?: string;
  fetch?: typeof fetch;
}

/** The typed client of the studio API; wrap its calls in `unwrap`. */
export function createApi({ baseUrl = "", fetch: fetchImpl }: ApiOptions = {}) {
  return createClient<paths>({ baseUrl, fetch: fetchImpl });
}

export const api = createApi();
