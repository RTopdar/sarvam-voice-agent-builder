// Registration form. On success it signs the new account in straight away and opens the apps list.
import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Box, Button, Link, TextField } from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useNavigate } from "react-router";
import { z } from "zod";
import { AuthShell } from "./AuthShell";
import { applyServerError } from "../../lib/apiError";
import { useRegisterMutation } from "./authApi";
import { useSignIn } from "./useSignIn";

// Mirrors backend UserCreate: password 8..128, full_name 1..200.
const schema = z
  .object({
    email: z.email("Enter a valid email"),
    full_name: z.string().max(200, "At most 200 characters"),
    password: z.string().min(8, "Password must be at least 8 characters").max(128, "At most 128 characters"),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "Passwords do not match" });
type Form = z.infer<typeof schema>;
const FIELDS = ["email", "full_name", "password"];

/** Registration route. Server 409 and 422 errors are attached to the matching fields where possible. */
export function SignupPage() {
  const navigate = useNavigate();
  const [registerUser] = useRegisterMutation();
  const signIn = useSignIn();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, setError: setFieldError, formState } = useForm<Form>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", full_name: "", password: "", confirm: "" },
  });
  const { errors } = formState;

  const onSubmit = async (v: Form) => {
    setError(null);
    const name = v.full_name.trim();
    // An empty optional name is left out of the request rather than sent as an empty string.
    const res = await registerUser({ email: v.email, password: v.password, ...(name && { full_name: name }) });
    if (res.error) return setError(applyServerError(res.error, setFieldError, (p) => FIELDS.includes(p), "email"));
    const err = await signIn(v.email, v.password);
    if (err) return setError(err);
    void navigate("/apps", { replace: true });
  };

  return (
    <AuthShell title="Create an account">
      <Box component="form" onSubmit={handleSubmit(onSubmit)} noValidate sx={{ display: "grid", gap: 4 }}>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField label="Email" type="email" autoComplete="username" {...register("email")}
          error={!!errors.email} helperText={errors.email?.message} />
        <TextField label="Full name (optional)" autoComplete="name" {...register("full_name")}
          error={!!errors.full_name} helperText={errors.full_name?.message} />
        <TextField label="Password" type="password" autoComplete="new-password" {...register("password")}
          error={!!errors.password} helperText={errors.password?.message} />
        <TextField label="Confirm password" type="password" autoComplete="new-password" {...register("confirm")}
          error={!!errors.confirm} helperText={errors.confirm?.message} />
        <Button type="submit" variant="contained" size="large" fullWidth disabled={formState.isSubmitting}>Create account</Button>
        <Link component={RouterLink} to="/login" variant="body2">Already have an account? Sign in</Link>
      </Box>
    </AuthShell>
  );
}
