// Sign-in flow shared by the login and signup pages.
import { useAppDispatch } from "../../app/hooks";
import { errorMessage } from "../../lib/apiError";
import { useLazyMeQuery, useLoginMutation } from "./authApi";
import { tokensReceived, userLoaded } from "./authSlice";

/** Login + load current user. Resolves to an error message, or null on success. */
export function useSignIn() {
  const dispatch = useAppDispatch();
  const [login] = useLoginMutation();
  const [loadMe] = useLazyMeQuery();
  return async (email: string, password: string): Promise<string | null> => {
    const tokens = await login({ email, password });
    if (tokens.error) return errorMessage(tokens.error, "Login failed");
    dispatch(tokensReceived(tokens.data));
    const me = await loadMe();
    if (!me.data) return "Could not load user";
    dispatch(userLoaded(me.data));
    return null;
  };
}
