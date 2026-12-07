// Sign-in form. After a successful sign-in it returns the user to the page they were sent from, if any.
import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Box, Button, Link, TextField } from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useLocation, useNavigate } from "react-router";
import { z } from "zod";
import { AuthShell } from "./AuthShell";
import { useSignIn } from "./useSignIn";

const schema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});
type Form = z.infer<typeof schema>;

/** Sign-in route. Redirects back to the page the user asked for before being sent to login. */
export function LoginPage() {
  const navigate = useNavigate();
  const requested = (useLocation().state as { from?: string } | null)?.from;
  // Only same-origin paths are accepted: a protocol-relative "//host" value is rejected, so the redirect cannot leave the site.
  const from = requested && /^\/(?!\/)/.test(requested) ? requested : "/apps";
  const signIn = useSignIn();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<Form>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values: Form) => {
    setError(null);
    const err = await signIn(values.email, values.password);
    if (err) return setError(err);
    void navigate(from, { replace: true });
  };

  return (
    <AuthShell title="Sign in">
      <Box component="form" onSubmit={handleSubmit(onSubmit)} noValidate sx={{ display: "grid", gap: 4 }}>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField label="Email" type="email" autoComplete="username" {...register("email")}
          error={!!formState.errors.email} helperText={formState.errors.email?.message} />
        <TextField label="Password" type="password" autoComplete="current-password" {...register("password")}
          error={!!formState.errors.password} helperText={formState.errors.password?.message} />
        <Button type="submit" variant="contained" size="large" fullWidth disabled={formState.isSubmitting}>Sign in</Button>
        <Link component={RouterLink} to="/signup" variant="body2">Create an account</Link>
      </Box>
    </AuthShell>
  );
}
