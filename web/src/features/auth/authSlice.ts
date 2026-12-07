// Auth state (tokens and current user), its localStorage persistence, and the actions that set or clear it.
import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  preferred_language: string | null;
  created_at: string;
}
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}
export interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
}

// Tokens in localStorage are readable by any XSS. Accepted for an internal admin tool
// behind the BPO network; httpOnly cookies are the upgrade path.
export const STORAGE_KEY = "vap.auth";

/** The stored session, or an empty one when storage is missing or unreadable. */
export function loadAuth(): AuthState {
  const empty: AuthState = { accessToken: null, refreshToken: null, user: null };
  try {
    return { ...empty, ...JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}") };
  } catch {
    return empty;
  }
}

const slice = createSlice({
  name: "auth",
  initialState: loadAuth,
  reducers: {
    tokensReceived(s, a: PayloadAction<TokenPair>) {
      s.accessToken = a.payload.access_token;
      s.refreshToken = a.payload.refresh_token;
    },
    userLoaded(s, a: PayloadAction<User>) {
      s.user = a.payload;
    },
    authReplaced(_s, a: PayloadAction<AuthState>) {
      return a.payload;
    },
    loggedOut() {
      return { accessToken: null, refreshToken: null, user: null };
    },
  },
});

export const { tokensReceived, userLoaded, authReplaced, loggedOut } = slice.actions;
export const authReducer = slice.reducer;

type Root = { auth: AuthState };
/** True while an access token is held. The route guards use it to choose between login and the app. */
export const selectIsAuthenticated = (s: Root) => s.auth.accessToken !== null;
/** True when the signed-in user is a superuser. This gates the admin area. */
export const selectIsAdmin = (s: Root) => s.auth.user?.is_superuser === true;
