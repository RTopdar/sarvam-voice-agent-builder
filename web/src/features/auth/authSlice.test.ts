import { beforeEach, expect, it } from "vitest";
import { makeStore } from "../../app/store";
import { loggedOut, STORAGE_KEY, tokensReceived } from "./authSlice";

beforeEach(() => localStorage.clear());

it("tokensReceived persists to localStorage; loggedOut clears it", () => {
  const store = makeStore();
  store.dispatch(tokensReceived({ access_token: "a", refresh_token: "r", token_type: "bearer" }));
  expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).accessToken).toBe("a");
  store.dispatch(loggedOut());
  expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
  expect(store.getState().auth.accessToken).toBeNull();
});
