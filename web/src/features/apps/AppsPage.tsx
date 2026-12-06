import { zodResolver } from "@hookform/resolvers/zod";
import {
  Alert, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Link, Paper, Stack, Table, TableBody,
  TableCell, TableHead, TableRow, Typography,
} from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useNavigate } from "react-router";
import { applyServerError, errorMessage } from "../../lib/apiError";
import { NumberInput, TextInput } from "../../lib/fields";
import { APP_FIELD_PATHS, appCreateSchema, type AppCreateForm } from "./appSchema";
import { useCreateAppMutation, useListAppsQuery } from "./appsApi";
import { LanguageSelect } from "./LanguageSelect";

function CreateAppDialog({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const [create] = useCreateAppMutation();
  const [error, setMessage] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm<AppCreateForm>({
    resolver: zodResolver(appCreateSchema),
    defaultValues: { name: "", slug: "", general_instruction: "", default_language: "en-IN", history_window: 20 },
  });
  const onSubmit = async (body: AppCreateForm) => {
    setMessage(null);
    const res = await create(body);
    if (res.error) return setMessage(applyServerError(res.error, setError, (p) => APP_FIELD_PATHS.has(p), "slug"));
    void navigate(`/apps/${res.data.id}`);
  };
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm" aria-labelledby="create-app-title">
      <form onSubmit={handleSubmit(onSubmit)} noValidate>
        <DialogTitle id="create-app-title">Create app</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            <TextInput control={control} name="name" label="Name" required />
            <TextInput control={control} name="slug" label="Slug" required helperText="Lowercase letters, digits, hyphens" />
            <LanguageSelect control={control} name="default_language" />
            <NumberInput control={control} name="history_window" label="History window" helperText="2 - 100 messages" />
            <TextInput control={control} name="general_instruction" label="General instruction" multiline minRows={3} />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={formState.isSubmitting}>Create</Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}

export default function AppsPage() {
  const apps = useListAppsQuery();
  const [creating, setCreating] = useState(false);
  return (
    <Stack spacing={2}>
      <Stack direction="row" sx={{ alignItems: "center" }}>
        <Typography variant="h4" component="h1" sx={{ flexGrow: 1 }}>Apps</Typography>
        <Button variant="contained" onClick={() => setCreating(true)}>Create app</Button>
      </Stack>
      {apps.isError && <Alert severity="error">{errorMessage(apps.error)}</Alert>}
      <Paper variant="outlined">
        <Table aria-label="Apps">
          <TableHead>
            <TableRow><TableCell>Name</TableCell><TableCell>Slug</TableCell><TableCell>Agents</TableCell><TableCell>Status</TableCell><TableCell>Language</TableCell></TableRow>
          </TableHead>
          <TableBody>
            {apps.data?.map((a) => (
              <TableRow key={a.id} hover>
                <TableCell><Link component={RouterLink} to={`/apps/${a.id}`}>{a.name}</Link></TableCell>
                <TableCell>{a.slug}</TableCell>
                <TableCell>{a.agent_count}</TableCell>
                <TableCell><Chip size="small" color={a.ready ? "success" : "warning"} label={a.ready ? "Ready" : "Not ready"} /></TableCell>
                <TableCell>{a.default_language}</TableCell>
              </TableRow>
            ))}
            {apps.data?.length === 0 && <TableRow><TableCell colSpan={5}>No apps yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </Paper>
      {creating && <CreateAppDialog onClose={() => setCreating(false)} />}
    </Stack>
  );
}
