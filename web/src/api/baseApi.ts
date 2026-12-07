// Shared RTK Query API: attaches the access token, retries only safe reads, and refreshes tokens once for parallel 401s and other tabs.
import { createApi, fetchBaseQuery, retry, type BaseQueryApi, type BaseQueryFn, type FetchArgs, type FetchBaseQueryError } from "@reduxjs/toolkit/query/react";
import { authReplaced, loadAuth, loggedOut, tokensReceived, type AuthState, type TokenPair } from "../features/auth/authSlice";

const fetchQuery = fetchBaseQuery({
  baseUrl: `${location.origin}/api/v1`,
  prepareHeaders: (headers, { getState }) => {
    const token = (getState() as { auth: AuthState }).auth.accessToken;
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return headers;
  },
});

// Retry only idempotent reads, and only on network/5xx failures; writes and 4xx surface the first error.
const isTransient = (status: unknown) =>
  status === "FETCH_ERROR" || status === "TIMEOUT_ERROR" || (typeof status === "number" && status >= 500);
const retryingFetch: typeof fetchQuery = retry(
  async (args, api, extra) => {
    const result = await fetchQuery(args, api, extra);
    if (result.error && !isTransient(result.error.status)) retry.fail(result.error);
    return result;
  },
  { maxRetries: 2, backoff: async (attempt) => new Promise((r) => setTimeout(r, 200 * 2 ** attempt)) },
);
const rawBaseQuery: typeof fetchQuery = (args, api, extra) =>
  (typeof args === "string" || (args.method ?? "GET").toUpperCase() === "GET" ? retryingFetch : fetchQuery)(args, api, extra);

// Auth calls never trigger a refresh: their 401 goes straight back to the caller.
const AUTH_PATHS = ["/auth/login", "/auth/refresh", "/auth/logout"];
const pathOf = (a: string | FetchArgs) => (typeof a === "string" ? a : a.url);

const REFRESH_TIMEOUT_MS = 15_000; // a hung refresh must not hold the cross-tab lock forever
type RefreshOutcome = "ok" | "dead" | "failed";
// Shared in-flight refresh so parallel 401s refresh once.
let refreshing: Promise<RefreshOutcome> | null = null;

// Cross-tab mutex: two tabs rotating the same refresh token would trip the server's reuse detection.
const withRefreshLock = <T>(fn: () => Promise<T>): Promise<T> =>
  navigator.locks ? navigator.locks.request("vap-refresh", fn) : fn();

type Api = Pick<BaseQueryApi, "getState" | "dispatch" | "signal" | "abort" | "endpoint" | "type" | "extra" | "forced">;
const authOf = (api: Api) => (api.getState() as { auth: AuthState }).auth;

function singleFlightRefresh(api: Api, extra: object): Promise<RefreshOutcome> {
  refreshing ??= (async (): Promise<RefreshOutcome> => {
    try {
      return await withRefreshLock(async (): Promise<RefreshOutcome> => {
        // Another tab may have rotated the token while we waited for the lock.
        const stored = loadAuth();
        if (stored.refreshToken && stored.refreshToken !== authOf(api).refreshToken) {
          api.dispatch(authReplaced(stored));
          return "ok";
        }
        const refreshToken = authOf(api).refreshToken;
        if (!refreshToken) return "dead";
        const r = await rawBaseQuery(
          { url: "/auth/refresh", method: "POST", body: { refresh_token: refreshToken }, timeout: REFRESH_TIMEOUT_MS },
          api,
          extra,
        );
        if (r.data) {
          api.dispatch(tokensReceived(r.data as TokenPair));
          return "ok";
        }
        return r.error?.status === 401 || r.error?.status === 403 ? "dead" : "failed";
      });
    } finally {
      queueMicrotask(() => (refreshing = null));
    }
  })();
  return refreshing;
}

/** Base query used by every endpoint: on a 401 it refreshes the token once, then retries the request. */
export const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extra,
) => {
  const auth = () => (api.getState() as { auth: AuthState }).auth;
  const sentToken = auth().accessToken;
  const result = await rawBaseQuery(args, api, extra);
  if (result.error?.status !== 401 || AUTH_PATHS.includes(pathOf(args))) return result;

  // Token already rotated (late 401) or rotated by another tab: just retry, no refresh.
  if (!refreshing && auth().accessToken === sentToken) {
    const stored = loadAuth();
    if (stored.refreshToken && stored.refreshToken !== auth().refreshToken) api.dispatch(authReplaced(stored));
  }
  if (auth().accessToken !== sentToken) return retryOnce();

  const outcome = await singleFlightRefresh(api, extra);
  if (outcome === "failed") return result;
  if (outcome === "dead") {
    api.dispatch(loggedOut());
    return result;
  }
  return retryOnce();

  async function retryOnce() {
    const retry = await rawBaseQuery(args, api, extra);
    if (retry.error?.status === 401) api.dispatch(loggedOut());
    return retry;
  }
};

export const baseApi = createApi({
  reducerPath: "api",
  baseQuery: baseQueryWithReauth,
  tagTypes: ["App", "Agent", "Template", "Price", "Model", "Latency", "Conversation"],
  endpoints: () => ({}),
});

let host: Pick<Api, "getState" | "dispatch"> | null = null;
/** Lets non-RTK callers (the call socket) refresh the access token; called once from the store module. */
export const bindRefreshHost = (h: Pick<Api, "getState" | "dispatch">) => (host = h);

/** Returns a fresh access token, or null when the session is gone or the refresh could not complete. */
export async function refreshAccessToken(): Promise<string | null> {
  if (!host) return null;
  const api: Api = { ...host, signal: new AbortController().signal, abort: () => {}, endpoint: "refreshAccessToken", type: "mutation", forced: true, extra: {} };
  const outcome = await singleFlightRefresh(api, {});
  if (outcome === "dead") host.dispatch(loggedOut());
  return outcome === "ok" ? authOf(api).accessToken : null;
}
