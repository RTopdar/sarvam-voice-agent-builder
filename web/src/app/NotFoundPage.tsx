// Fallback page for unmatched URLs, rendered inside the app shell.
import { Typography } from "@mui/material";

/** Shown for any URL that matches no route under the app shell. */
export default function NotFoundPage() {
  return <Typography variant="h4" component="h1">Page not found</Typography>;
}
