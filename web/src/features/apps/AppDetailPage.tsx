import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Button, Chip, CircularProgress, List, ListItem, ListItemText, Paper, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useParams } from "react-router";
import { applyServerError, errorMessage } from "../../lib/apiError";
import { NumberInput, TextInput } from "../../lib/fields";
import type { App } from "../../types/api";
import { useListAgentsQuery } from "../agents/agentsApi";
import { APP_FIELD_PATHS, appEditSchema, type AppEditForm } from "./appSchema";
import { useGetAppQuery, useUpdateAppMutation } from "./appsApi";
import { LanguageSelect } from "./LanguageSelect";

function AppForm({ app }: { app: App }) {
  const [update] = useUpdateAppMutation();
  const [message, setMessage] = useState<{ severity: "error" | "success"; text: string } | null>(null);
  const { control, handleSubmit, setError, reset, formState } = useForm<AppEditForm>({
    resolver: zodResolver(appEditSchema),
    defaultValues: {
      name: app.name, general_instruction: app.general_instruction, default_language: app.default_language, history_window: app.history_window,
    },
  });
  // Follow server data without clobbering edits typed meanwhile.
  useEffect(() => {
    reset(
      { name: app.name, general_instruction: app.general_instruction, default_language: app.default_language, history_window: app.history_window },
      { keepDirtyValues: true },
    );
  }, [app, reset]);
  const onSubmit = async (body: AppEditForm) => {
    const res = await update({ id: app.id, body });
    if (res.error) {
      const rest = applyServerError(res.error, setError, (p) => APP_FIELD_PATHS.has(p));
      return setMessage(rest ? { severity: "error", text: rest } : null);
    }
    setMessage({ severity: "success", text: "Saved" });
  };
  return (
    <Stack component="form" spacing={2} onSubmit={handleSubmit(onSubmit)} noValidate aria-label="App settings">
      {message && <Alert severity={message.severity}>{message.text}</Alert>}
      <TextInput control={control} name="name" label="Name" required />
      <TextInput control={control} name="general_instruction" label="General instruction" multiline minRows={4}
        helperText="Shared by every agent in this app (max 10000 characters)" />
      <NumberInput control={control} name="history_window" label="History window" helperText="2 - 100 messages" />
      <LanguageSelect control={control} name="default_language" />
      <div><Button type="submit" variant="contained" disabled={formState.isSubmitting}>Save</Button></div>
    </Stack>
  );
}

export default function AppDetailPage() {
  const { appId = "" } = useParams();
  const app = useGetAppQuery(appId);
  const agents = useListAgentsQuery(appId);
  if (app.isLoading) return <CircularProgress aria-label="Loading app" />;
  if (!app.data) return <Alert severity="error">{errorMessage(app.error, "App not found")}</Alert>;
  const a = app.data;
  return (
    <Stack spacing={3}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <Typography variant="h4" component="h1">{a.name}</Typography>
        <Chip color={a.ready ? "success" : "warning"} label={a.ready ? "Ready" : "Not ready"} />
      </Stack>
      {!a.ready && <Alert severity="warning">Not ready: this app has no orchestrator agent. Add an agent and make it the orchestrator.</Alert>}
      <AppForm app={a} />
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack direction="row" sx={{ alignItems: "center" }}>
          <Typography variant="h6" component="h2" sx={{ flexGrow: 1 }}>Agents</Typography>
          <Button component={RouterLink} to={`/apps/${a.id}/agents/new`} variant="outlined">Add agent</Button>
        </Stack>
        <List aria-label="Agents">
          {agents.data?.map((g) => (
            <ListItem key={g.id} disablePadding secondaryAction={g.is_orchestrator && <Chip size="small" color="primary" label="Orchestrator" />}>
              <Button component={RouterLink} to={`/apps/${a.id}/agents/${g.id}`} sx={{ justifyContent: "flex-start", flexGrow: 1 }}>
                <ListItemText primary={g.name} secondary={g.slug} />
              </Button>
            </ListItem>
          ))}
          {agents.data?.length === 0 && <ListItem><ListItemText primary="No agents yet." /></ListItem>}
        </List>
      </Paper>
    </Stack>
  );
}
