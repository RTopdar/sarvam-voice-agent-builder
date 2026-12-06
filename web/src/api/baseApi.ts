import { createApi, fetchBaseQuery, type BaseQueryFn, type FetchArgs, type FetchBaseQueryError } from "@reduxjs/toolkit/query/react";
import { loggedOut, tokensReceived, type AuthState, type TokenPair } from "../features/auth/authSlice";

const rawBaseQuery = fetchBaseQuery({
  baseUrl: `${location.origin}/api/v1`,
  prepareHeaders: (headers, { getState }) => {
    const token = (getState() as { auth: AuthState }).auth.accessToken;
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return headers;
  },
});

const AUTH_PATHS = ["/auth/login", "/auth/refresh"];
const pathOf = (a: string | FetchArgs) => (typeof a === "string" ? a : a.url);

// Shared in-flight refresh so parallel 401s refresh once.
let refreshing: Promise<boolean> | null = null;

export const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extra,
) => {
  const result = await rawBaseQuery(args, api, extra);
  if (result.error?.status !== 401 || AUTH_PATHS.includes(pathOf(args))) return result;

  const refreshToken = (api.getState() as { auth: AuthState }).auth.refreshToken;
  refreshing ??= (async () => {
    try {
      if (!refreshToken) return false;
      const r = await rawBaseQuery(
        { url: "/auth/refresh", method: "POST", body: { refresh_token: refreshToken } },
        api,
        extra,
      );
      if (!r.data) return false;
      api.dispatch(tokensReceived(r.data as TokenPair));
      return true;
    } finally {
      queueMicrotask(() => (refreshing = null));
    }
  })();

  if (!(await refreshing)) {
    api.dispatch(loggedOut());
    return result;
  }
  const retry = await rawBaseQuery(args, api, extra);
  if (retry.error?.status === 401) api.dispatch(loggedOut());
  return retry;
};

export const baseApi = createApi({
  reducerPath: "api",
  baseQuery: baseQueryWithReauth,
  tagTypes: ["App", "Agent", "Template", "Price", "Model", "Latency"],
  endpoints: () => ({}),
});
