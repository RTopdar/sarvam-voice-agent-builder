import { configureStore } from "@reduxjs/toolkit";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { authReducer, tokensReceived } from "../features/auth/authSlice";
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
});

it("failed refresh logs out", async () => {
  const { store, ping } = setup(() => json(401));
  await ping(1);
  expect(store.getState().auth.accessToken).toBeNull();
});
