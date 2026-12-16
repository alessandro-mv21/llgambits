import { describe, expect, it } from "vitest";
import { ApiError, createApi, unwrap } from "./client";

function jsonFetch(status: number, body: unknown): typeof fetch {
  return async () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json" },
    });
}

const baseUrl = "http://studio.test";

async function failureOf(fetchImpl: typeof fetch): Promise<unknown> {
  const api = createApi({ baseUrl, fetch: fetchImpl });
  return unwrap(api.GET("/api/health")).then(
    () => {
      throw new Error("expected the call to fail");
    },
    (error: unknown) => error,
  );
}

describe("api client", () => {
  it("returns the data of a successful call", async () => {
    const api = createApi({ baseUrl, fetch: jsonFetch(200, { status: "ok" }) });
    expect(await unwrap(api.GET("/api/health"))).toEqual({ status: "ok" });
  });

  it("throws an ApiError with the error shape of the server", async () => {
    const failure = await failureOf(
      jsonFetch(404, {
        error: {
          message: "No such project.",
          path: "/p",
          field: null,
          details: null,
        },
      }),
    );
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({
      status: 404,
      message: "No such project.",
      path: "/p",
      field: null,
    });
  });

  it("throws an ApiError when the answer is not the error shape", async () => {
    const failure = await failureOf(
      async () => new Response("bad gateway", { status: 502 }),
    );
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status: 502 });
  });

  it("throws an ApiError when a successful answer is not valid JSON", async () => {
    const failure = await failureOf(
      async () =>
        new Response("not json", {
          status: 200,
          headers: { "content-type": "application/json" },
        }),
    );
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status: 0 });
  });

  it("throws an ApiError of status 0 when the server is unreachable", async () => {
    const failure = await failureOf(async () => {
      throw new TypeError("fetch failed");
    });
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status: 0 });
    expect((failure as ApiError).message).toContain("Cannot reach");
  });

  it("lets an aborted request stay an AbortError", async () => {
    const abort = new DOMException("aborted", "AbortError");
    const failure = await failureOf(async () => {
      throw abort;
    });
    expect(failure).toBe(abort);
  });
});
