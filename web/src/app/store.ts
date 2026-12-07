import { configureStore, createListenerMiddleware } from "@reduxjs/toolkit";
import { baseApi, bindRefreshHost } from "../api/baseApi";
import { authReducer, authReplaced, loadAuth, loggedOut, STORAGE_KEY } from "../features/auth/authSlice";

export function makeStore() {
  const listener = createListenerMiddleware();
  const store = configureStore({
    reducer: { auth: authReducer, [baseApi.reducerPath]: baseApi.reducer },
    middleware: (gdm) => gdm().prepend(listener.middleware).concat(baseApi.middleware),
  });
  // No data may survive into the next login.
  listener.startListening({ actionCreator: loggedOut, effect: (_a, api) => {
      api.dispatch(baseApi.util.resetApiState());
    } });
  let prev = store.getState().auth;
  store.subscribe(() => {
    const { auth } = store.getState();
    if (auth === prev) return;
    prev = auth;
    if (auth.accessToken) localStorage.setItem(STORAGE_KEY, JSON.stringify(auth));
    else localStorage.removeItem(STORAGE_KEY);
  });
  return store;
}

/** Mirror auth changes made in other tabs; removal is a logout without a server call. */
export function listenForTabSync(target: Pick<ReturnType<typeof makeStore>, "dispatch">) {
  window.addEventListener("storage", (e) => {
    if (e.key !== STORAGE_KEY && e.key !== null) return;
    const next = loadAuth();
    target.dispatch(next.accessToken ? authReplaced(next) : loggedOut());
  });
}

export const store = makeStore();
bindRefreshHost(store);
listenForTabSync(store);
export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
