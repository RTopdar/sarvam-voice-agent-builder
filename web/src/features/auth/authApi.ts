// Auth endpoints (login, register, revoke, current user) and the logout action that ties them to local state.
import { baseApi } from "../../api/baseApi";
import type { AppDispatch, RootState } from "../../app/store";
import { loggedOut, type TokenPair, type User } from "./authSlice";

/** Auth endpoints: login, register, revoke a refresh token, and load the current user. */
export const authApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    login: b.mutation<TokenPair, { email: string; password: string }>({
      // Backend uses OAuth2 password form: field "username" carries the email.
      query: ({ email, password }) => ({
        url: "/auth/login",
        method: "POST",
        body: new URLSearchParams({ username: email, password }),
      }),
    }),
    register: b.mutation<User, { email: string; password: string; full_name?: string }>({
      query: (body) => ({ url: "/auth/register", method: "POST", body }),
    }),
    revoke: b.mutation<void, string>({
      query: (refresh_token) => ({ url: "/auth/logout", method: "POST", body: { refresh_token } }),
    }),
    me: b.query<User, void>({ query: () => "/users/me" }),
  }),
});

export const { useLoginMutation, useLazyMeQuery, useRegisterMutation } = authApi;

// User-initiated logout: best-effort server-side revoke, then clear local state.
// Forced logouts (dead refresh token) dispatch loggedOut directly and skip this.
export const logout = () => (dispatch: AppDispatch, getState: () => RootState) => {
  const token = getState().auth.refreshToken;
  if (token) void dispatch(authApi.endpoints.revoke.initiate(token)).unwrap().catch(() => undefined);
  dispatch(loggedOut());
};
