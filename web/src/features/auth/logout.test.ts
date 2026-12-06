import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { makeStore, listenForTabSync } from "../../app/store";
import { baseApi } from "../../api/baseApi";
import { logout } from "./authApi";
import { STORAGE_KEY, tokensReceived } from "./authSlice";

const login = (store: ReturnType<typeof makeStore>) =>
  store.dispatch(tokensReceived({ access_token: "a", refresh_token: "r1", token_type: "bearer" }));

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

it("logout thunk posts the refresh token once, then clears state", async () => {
  const bodies: string[] = [];
  vi.stubGlobal("fetch", async (r: Request) => {
    bodies.push(`${r.method} ${new URL(r.url).pathname} ${await r.clone().text()}`);
    return new Response(null, { status: 204 });
  });
  const store = makeStore();
  login(store);
  store.dispatch(logout());
  expect(store.getState().auth.accessToken).toBeNull();
  await vi.waitFor(() => expect(bodies).toHaveLength(1));
  expect(bodies[0]).toBe('POST /api/v1/auth/logout {"refresh_token":"r1"}');
});

it("logout without a token makes no request", async () => {
  const urls: string[] = [];
  vi.stubGlobal("fetch", async (r: Request) => {
    urls.push(r.url);
    return new Response(null, { status: 204 });
  });
  makeStore().dispatch(logout());
  await new Promise((r) => setTimeout(r, 20));
  expect(urls.filter((u) => u.endsWith("/auth/logout"))).toHaveLength(0);
});

it("cached query data is gone after logout", async () => {
  vi.stubGlobal("fetch", async () => new Response(JSON.stringify({ ok: 1 }), { status: 200, headers: { "Content-Type": "application/json" } }));
  const store = makeStore();
  login(store);
  const ep = baseApi.injectEndpoints({ overrideExisting: true, endpoints: (b) => ({ x: b.query<unknown, void>({ query: () => "/x" }) }) });
  await store.dispatch(ep.endpoints.x.initiate());
  expect(Object.keys(store.getState().api.queries)).toHaveLength(1);
  store.dispatch(logout());
  expect(Object.keys(store.getState().api.queries)).toHaveLength(0);
});

it("storage event from another tab rehydrates, removal logs out", () => {
  const store = makeStore();
  listenForTabSync(store);
  const next = { accessToken: "t2", refreshToken: "r2", user: null };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
  expect(store.getState().auth.accessToken).toBe("t2");
  localStorage.removeItem(STORAGE_KEY);
  window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
  expect(store.getState().auth.accessToken).toBeNull();
});
