import { configureStore } from "@reduxjs/toolkit";
import { baseApi } from "../api/baseApi";
import { authReducer, STORAGE_KEY } from "../features/auth/authSlice";

export function makeStore() {
  const store = configureStore({
    reducer: { auth: authReducer, [baseApi.reducerPath]: baseApi.reducer },
    middleware: (gdm) => gdm().concat(baseApi.middleware),
  });
  store.subscribe(() => {
    const { auth } = store.getState();
    if (auth.accessToken) localStorage.setItem(STORAGE_KEY, JSON.stringify(auth));
    else localStorage.removeItem(STORAGE_KEY);
  });
  return store;
}

export const store = makeStore();
export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
