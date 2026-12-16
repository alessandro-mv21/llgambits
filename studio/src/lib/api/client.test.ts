import { describe, expect, it } from "vitest";
import { ApiError, createApi, unwrap } from "./client";

function jsonFetch(status: number, body: unknown): typeof fetch {
  return async () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json" },
    });
}

const options = { baseUrl: "http://studio.test" };

describe("api client", () => {
  it("returns the data of a successful call", async () => {
    const api = createApi({
      ...options,
      fetch: jsonFetch(200, { status: "ok" }),
    });
    expect(unwrap(await api.GET("/api/health"))).toEqual({ status: "ok" });
  });

  it("throws an ApiError with the error shape of the server", async () => {
    const body = {
      error: {
        message: "No such project.",
        path: "/p",
        field: null,
        details: null,
      },
    };
    const api = createApi({ ...options, fetch: jsonFetch(404, body) });
    const failure = await api
      .GET("/api/health")
      .then(unwrap)
      .catch((e: unknown) => e);
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({
      status: 404,
      message: "No such project.",
      path: "/p",
      field: null,
    });
  });

  it("throws an ApiError when the answer is not the error shape", async () => {
    const api = createApi({
      ...options,
      fetch: async () => new Response("bad gateway", { status: 502 }),
    });
    const failure = await api
      .GET("/api/health")
      .then(unwrap)
      .catch((e: unknown) => e);
    expect(failure).toMatchObject({ name: "ApiError", status: 502 });
  });

  it("throws an ApiError of status 0 when the server is unreachable", async () => {
    const api = createApi({
      ...options,
      fetch: async () => {
        throw new TypeError("fetch failed");
      },
    });
    const failure = await api.GET("/api/health").catch((e: unknown) => e);
    expect(failure).toMatchObject({ name: "ApiError", status: 0 });
  });
});
