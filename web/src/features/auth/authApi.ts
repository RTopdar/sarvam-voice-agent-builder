import { baseApi } from "../../api/baseApi";
import type { TokenPair, User } from "./authSlice";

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
    me: b.query<User, void>({ query: () => "/users/me" }),
  }),
});

export const { useLoginMutation, useLazyMeQuery } = authApi;
