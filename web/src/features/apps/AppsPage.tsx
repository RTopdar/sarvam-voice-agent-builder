import { zodResolver } from "@hookform/resolvers/zod";
// App list with a create dialog. The dialog is open whenever the URL has ?new=1, which is how the command palette opens it.
import GraphicEq from "@mui/icons-material/GraphicEq";
import { Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Link, Stack, Typography } from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useNavigate, useSearchParams } from "react-router";
import { DataTable, type Column } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { StatusChip } from "../../components/StatusChip";
import { applyServerError, errorMessage } from "../../lib/apiError";
import { NumberInput, TextInput } from "../../lib/fields";
import type { App } from "../../types/api";
import { APP_FIELD_PATHS, appCreateSchema, type AppCreateForm } from "./appSchema";
import { useCreateAppMutation, useListAppsQuery } from "./appsApi";
import { LanguageSelect } from "./LanguageSelect";
import { MONO_FONT } from "../../lib/constants";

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
          <Stack spacing={4} sx={{ pt: 1 }}>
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


/** Route element for the app list. The create dialog opens when the URL has `?new=1`. */
export default function AppsPage() {
  const apps = useListAppsQuery();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  // The command palette opens this dialog through ?new=1.
  const creating = params.get("new") === "1";
  const openCreate = () => setParams({ new: "1" });
  const columns: Column<App>[] = [
    { key: "name", header: "Name", sortValue: (a) => a.name.toLowerCase(), render: (a) => (
      <>
        <Link component={RouterLink} to={`/apps/${a.id}`} onClick={(e) => e.stopPropagation()} sx={{ fontSize: 14, fontWeight: 550, color: "text.primary" }}>{a.name}</Link>
        <Typography variant="caption" color="text.secondary" display="block" sx={{ fontFamily: MONO_FONT }}>{a.slug}</Typography>
      </>
    ) },
    { key: "agents", header: "Agents", numeric: true, sortValue: (a) => a.agent_count, render: (a) => a.agent_count },
    { key: "status", header: "Status", render: (a) => <StatusChip tone={a.ready ? "success" : "warning"} label={a.ready ? "Ready" : "Not ready"} /> },
    { key: "language", header: "Language", render: (a) => a.default_language },
  ];
  return (
    <Box>
      <PageHeader title="Apps" actions={<><Button component={RouterLink} to="/talk" variant="outlined">Talk to an app</Button><Button variant="contained" onClick={openCreate}>Create app</Button></>} />
      {apps.isError && <Alert severity="error" sx={{ mb: 4 }}>{errorMessage(apps.error)}</Alert>}
      <DataTable label="Apps" columns={columns} rows={apps.data ?? []} getRowId={(a) => a.id} loading={apps.isLoading}
        onRowClick={(a) => void navigate(`/apps/${a.id}`)}
        empty={!apps.isError && (
          <EmptyState icon={<GraphicEq />} title="No apps yet" body="An app groups the agents that answer calls for one use case."
            action={<Button variant="contained" onClick={openCreate}>Create app</Button>}
            secondary={<Button component={RouterLink} to="/templates">Browse templates</Button>} />
        )} />
      {creating && <CreateAppDialog onClose={() => setParams({})} />}
    </Box>
  );
}
