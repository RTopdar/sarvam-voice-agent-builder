// Route guard for the login and signup pages: signed-in users are sent to the apps list.
import { Navigate, Outlet } from "react-router";
import { useAppSelector } from "../../app/hooks";
import { selectIsAuthenticated } from "./authSlice";

/** Login/signup are pointless when already signed in. */
export function PublicOnly() {
  return useAppSelector(selectIsAuthenticated) ? <Navigate to="/apps" replace /> : <Outlet />;
}
