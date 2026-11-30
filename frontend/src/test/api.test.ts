import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "@/lib/api";

afterEach(() => { vi.restoreAllMocks(); document.cookie = "aeai_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT"; });

describe("api client", () => {
  it("sends the CSRF cookie as a header on mutations, not on GET", async () => {
    document.cookie = "aeai_csrf=tok123";
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response("{}", { status: 200 }));
    await api.post("/x", { a: 1 });
    await api.get("/y");
    const [, postInit] = fetchMock.mock.calls[0];
    const [, getInit] = fetchMock.mock.calls[1];
    expect((postInit!.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok123");
    expect((postInit!.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
    expect((getInit!.headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/x");
  });

  it("maps FastAPI validation errors to field messages", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ detail: [{ field: "email", message: "bad email" }] }), { status: 422 }));
    const err = (await api.post("/auth/register", {}).catch((e: ApiError) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.fields.email).toBe("bad email");
  });

  it("hides server error details", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("Traceback…", { status: 500 }));
    const err = (await api.get("/boom").catch((e: ApiError) => e)) as ApiError;
    expect(err.message).toMatch(/Something went wrong/);
  });

  it("reports network failures clearly", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("offline"));
    const err = (await api.get("/x").catch((e: ApiError) => e)) as ApiError;
    expect(err.status).toBe(0);
  });
});
