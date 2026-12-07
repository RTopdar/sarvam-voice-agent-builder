// Route guard for the admin area: signed-out users go to login, and signed-in non-admins see a message instead of the app.
import { Alert, AlertTitle, Box, Button } from "@mui/material";
import { Navigate, Outlet, useLocation } from "react-router";
import { useAppDispatch, useAppSelector } from "../../app/hooks";
import { logout } from "./authApi";
import { selectIsAdmin, selectIsAuthenticated } from "./authSlice";

/** Guard for the admin area. Signed-out users go to login; signed-in non-admins see how to get access. */
export function RequireAdmin() {
  const dispatch = useAppDispatch();
  const location = useLocation();
  const authed = useAppSelector(selectIsAuthenticated);
  const admin = useAppSelector(selectIsAdmin);

  // The current path travels in router state so LoginPage can send the user back here after signing in.
  if (!authed) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (!admin) {
    return (
      <Box sx={{ p: 4 }}>
        <Alert severity="error" action={<Button color="inherit" onClick={() => dispatch(logout())}>Log out</Button>}>
          <AlertTitle>Admin access required</AlertTitle>
          Your account was created but it does not have admin rights. Ask an administrator to promote it
          (<code>python -m vap.cli create-admin --email &lt;your email&gt;</code>), then sign in again.
        </Alert>
      </Box>
    );
  }
  return <Outlet />;
}
