import { configureStore } from "@reduxjs/toolkit";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { authReducer, STORAGE_KEY, tokensReceived } from "../features/auth/authSlice";
import { baseApi } from "./baseApi";

const json = (status: number, body: unknown = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const tokens = { access_token: "new", refresh_token: "r2", token_type: "bearer" };
let calls: Request[];

function setup(handler: (r: Request) => Response | Promise<Response>) {
  calls = [];
  vi.stubGlobal("fetch", async (input: Request) => {
    calls.push(input.clone());
    return handler(input);
  });
  const store = configureStore({
    reducer: { auth: authReducer, [baseApi.reducerPath]: baseApi.reducer },
    middleware: (g) => g().concat(baseApi.middleware),
  });
  store.dispatch(tokensReceived({ access_token: "old", refresh_token: "r1", token_type: "bearer" }));
  const ep = baseApi.injectEndpoints({
    overrideExisting: true,
    endpoints: (b) => ({ ping: b.query<unknown, number>({ query: (n) => `/ping/${n}` }) }),
  });
  return { store, ping: (n: number) => store.dispatch(ep.endpoints.ping.initiate(n, { forceRefetch: true })) };
}

const count = (suffix: string) => calls.filter((c) => c.url.endsWith(suffix)).length;

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

it("baseQuery refreshes once on 401 then retries", async () => {
  const { store, ping } = setup((r) => {
    if (r.url.endsWith("/auth/refresh")) return json(200, tokens);
    return r.headers.get("Authorization") === "Bearer new" ? json(200, { ok: 1 }) : json(401);
  });
  const res = await ping(1);
  expect(res.data).toEqual({ ok: 1 });
  expect(count("/auth/refresh")).toBe(1);
  expect(store.getState().auth.accessToken).toBe("new");
});

it("parallel 401s trigger a single refresh", async () => {
  const { ping } = setup(async (r) => {
    if (r.url.endsWith("/auth/refresh")) return json(200, tokens);
    return r.headers.get("Authorization") === "Bearer new" ? json(200, {}) : json(401);
  });
  const res = await Promise.all([ping(1), ping(2), ping(3)]);
  expect(res.every((x) => x.isSuccess)).toBe(true);
  expect(count("/auth/refresh")).toBe(1);
});

it("second 401 logs out", async () => {
  const { store, ping } = setup((r) => (r.url.endsWith("/auth/refresh") ? json(200, tokens) : json(401)));
  const res = await ping(1);
  expect(res.isError).toBe(true);
  expect(store.getState().auth.accessToken).toBeNull();
  expect(count("/auth/logout")).toBe(0);
});

it("failed refresh logs out", async () => {
  const { store, ping } = setup(() => json(401));
  await ping(1);
  expect(store.getState().auth.accessToken).toBeNull();
  expect(count("/auth/logout")).toBe(0);
});

it("late 401 after refresh retries without a second refresh", async () => {
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  const { ping } = setup(async (r) => {
    if (r.url.endsWith("/auth/refresh")) return json(200, tokens);
    if (r.url.endsWith("/ping/2")) await gate; // in flight with the old token
    return r.headers.get("Authorization") === "Bearer new" ? json(200, {}) : json(401);
  });
  const slow = ping(2);
  const fast = await ping(1);
  expect(fast.isSuccess).toBe(true);
  release();
  expect((await slow).isSuccess).toBe(true);
  expect(count("/auth/refresh")).toBe(1);
});

it("adopts a newer token stored by another tab instead of refreshing", async () => {
  const { store, ping } = setup((r) =>
    r.headers.get("Authorization") === "Bearer tab2" ? json(200, {}) : json(401),
  );
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ accessToken: "tab2", refreshToken: "r9", user: null }));
  const res = await ping(1);
  expect(res.isSuccess).toBe(true);
  expect(count("/auth/refresh")).toBe(0);
  expect(store.getState().auth.refreshToken).toBe("r9");
});

it("refresh network error or 5xx does not log out", async () => {
  const { store, ping } = setup((r) => (r.url.endsWith("/auth/refresh") ? json(503) : json(401)));
  const res = await ping(1);
  expect(res.isError).toBe(true);
  expect(store.getState().auth.accessToken).toBe("old");
});

it("network error during refresh keeps the session", async () => {
  const { store, ping } = setup((r) => {
    if (r.url.endsWith("/auth/refresh")) throw new TypeError("network down");
    return json(401);
  });
  const res = await ping(1);
  expect(res.isError).toBe(true);
  expect(store.getState().auth.accessToken).toBe("old");
});

it("refresh runs inside the cross-tab lock", async () => {
  const names: string[] = [];
  vi.stubGlobal("navigator", { ...navigator, locks: { request: (n: string, fn: () => unknown) => (names.push(n), fn()) } });
  const { ping } = setup((r) => {
    if (r.url.endsWith("/auth/refresh")) return json(200, tokens);
    return r.headers.get("Authorization") === "Bearer new" ? json(200, {}) : json(401);
  });
  expect((await ping(1)).isSuccess).toBe(true);
  expect(names).toEqual(["vap-refresh"]);
  expect(count("/auth/refresh")).toBe(1);
});

it("skips the refresh when another tab rotated the token while waiting for the lock", async () => {
  const locks = {
    request: (_n: string, fn: () => unknown) => {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ accessToken: "tab2", refreshToken: "r9", user: null }));
      return fn();
    },
  };
  vi.stubGlobal("navigator", { ...navigator, locks });
  const { store, ping } = setup((r) => (r.headers.get("Authorization") === "Bearer tab2" ? json(200, {}) : json(401)));
  expect((await ping(1)).isSuccess).toBe(true);
  expect(count("/auth/refresh")).toBe(0);
  expect(store.getState().auth.refreshToken).toBe("r9");
});

it("a hung refresh times out without logging out", async () => {
  vi.useFakeTimers();
  try {
    const { store, ping } = setup((r) =>
      r.url.endsWith("/auth/refresh")
        ? new Promise<Response>((_, reject) => r.signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError"))))
        : json(401),
    );
    const pending = ping(1);
    await vi.advanceTimersByTimeAsync(15_000);
    expect((await pending).isError).toBe(true);
    expect(store.getState().auth.accessToken).toBe("old");
  } finally {
    vi.useRealTimers();
  }
});

it("GET retries transient 5xx then succeeds", async () => {
  let n = 0;
  const { ping } = setup(() => (++n < 3 ? json(503) : json(200, { ok: 1 })));
  expect((await ping(1)).data).toEqual({ ok: 1 });
  expect(count("/ping/1")).toBe(3);
});

it("GET does not retry 4xx", async () => {
  const { ping } = setup(() => json(404));
  expect((await ping(1)).isError).toBe(true);
  expect(count("/ping/1")).toBe(1);
});

it("writes are never retried", async () => {
  const { store } = setup(() => json(503));
  const ep = baseApi.injectEndpoints({
    overrideExisting: true,
    endpoints: (b) => ({ poke: b.mutation<unknown, void>({ query: () => ({ url: "/poke", method: "POST" }) }) }),
  });
  await store.dispatch(ep.endpoints.poke.initiate());
  expect(count("/poke")).toBe(1);
});
