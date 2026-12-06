import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Box, Button, Link, Paper, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useLocation, useNavigate } from "react-router";
import { z } from "zod";
import { useSignIn } from "./useSignIn";

const schema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});
type Form = z.infer<typeof schema>;

export function LoginPage() {
  const navigate = useNavigate();
  const requested = (useLocation().state as { from?: string } | null)?.from;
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
    <Box sx={{ display: "grid", placeItems: "center", minHeight: "100vh" }}>
      <Paper component="form" onSubmit={handleSubmit(onSubmit)} noValidate sx={{ p: 4, width: 360, display: "grid", gap: 2 }}>
        <Typography variant="h5" component="h1">Sign in</Typography>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField label="Email" type="email" autoComplete="username" {...register("email")}
          error={!!formState.errors.email} helperText={formState.errors.email?.message} />
        <TextField label="Password" type="password" autoComplete="current-password" {...register("password")}
          error={!!formState.errors.password} helperText={formState.errors.password?.message} />
        <Button type="submit" variant="contained" disabled={formState.isSubmitting}>Sign in</Button>
        <Link component={RouterLink} to="/signup" variant="body2">Create an account</Link>
      </Paper>
    </Box>
  );
}
