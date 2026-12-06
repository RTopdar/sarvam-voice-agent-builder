import { Alert, Box, Button } from "@mui/material";
import { Navigate, Outlet, useLocation } from "react-router";
import { useAppDispatch, useAppSelector } from "../../app/hooks";
import { logout } from "./authApi";
import { selectIsAdmin, selectIsAuthenticated } from "./authSlice";

export function RequireAdmin() {
  const dispatch = useAppDispatch();
  const location = useLocation();
  const authed = useAppSelector(selectIsAuthenticated);
  const admin = useAppSelector(selectIsAdmin);

  if (!authed) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (!admin) {
    return (
      <Box sx={{ p: 4 }}>
        <Alert severity="error" action={<Button color="inherit" onClick={() => dispatch(logout())}>Log out</Button>}>
          Admin access required
        </Alert>
      </Box>
    );
  }
  return <Outlet />;
}
