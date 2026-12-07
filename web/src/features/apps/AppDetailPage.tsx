// App detail page: the app's agents table, its status, and the settings form.
import { zodResolver } from "@hookform/resolvers/zod";
import GraphicEq from "@mui/icons-material/GraphicEq";
import Star from "@mui/icons-material/Star";
import { Alert, Box, Button, Link, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useParams } from "react-router";
import { DataTable, type Column } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { FormSkeleton } from "../../components/Skeletons";
import { PageHeader } from "../../components/PageHeader";
import { SectionCard } from "../../components/SectionCard";
import { StatusChip } from "../../components/StatusChip";
import { applyServerError, errorMessage } from "../../lib/apiError";
import { NumberInput, TextInput } from "../../lib/fields";
import type { Agent, App } from "../../types/api";
import { useListAgentsQuery } from "../agents/agentsApi";
import { APP_FIELD_PATHS, appEditSchema, type AppEditForm } from "./appSchema";
import { useGetAppQuery, useUpdateAppMutation } from "./appsApi";
import { LanguageSelect } from "./LanguageSelect";
import { MONO_FONT } from "../../lib/constants";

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
    <Stack component="form" spacing={4} onSubmit={handleSubmit(onSubmit)} noValidate aria-label="App settings">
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


/** Route element for one app: its agents table, with the orchestrator listed first, and its settings form. */
export default function AppDetailPage() {
  const { appId = "" } = useParams();
  const app = useGetAppQuery(appId);
  const agents = useListAgentsQuery(appId);
  if (app.isLoading) return <div role="status" aria-label="Loading app"><FormSkeleton rows={5} /></div>;
  if (!app.data) return <Alert severity="error">{errorMessage(app.error, "App not found")}</Alert>;
  const a = app.data;
  const sorted = [...(agents.data ?? [])].sort((x, y) => Number(y.is_orchestrator) - Number(x.is_orchestrator));
  const columns: Column<Agent>[] = [
    { key: "name", header: "Name", render: (g) => (
      <>
        <Link component={RouterLink} to={`/apps/${a.id}/agents/${g.id}`} sx={{ fontSize: 14, fontWeight: 550, color: "text.primary" }}>{g.name}</Link>
        <Typography variant="caption" color="text.secondary" display="block" sx={{ fontFamily: MONO_FONT }}>{g.slug}</Typography>
      </>
    ) },
    { key: "role", header: "Role", render: (g) => g.is_orchestrator
      ? <StatusChip tone="accent" label="Orchestrator" icon={<Star />} /> : <StatusChip tone="neutral" label="Department" dot={false} /> },
    { key: "model", header: "Model", render: (g) => <Typography variant="body2" sx={{ fontFamily: MONO_FONT }}>{g.model_name}</Typography> },
    { key: "voice", header: "Voice", render: (g) => g.voice.speaker },
  ];
  return (
    <Box>
      <PageHeader title={a.name} status={<StatusChip tone={a.ready ? "success" : "warning"} label={a.ready ? "Ready" : "Not ready"} />}
        description={<Typography component="span" variant="body2" sx={{ fontFamily: MONO_FONT }}>{a.slug}</Typography>}
        actions={<>
          {a.ready && <Button component={RouterLink} to={`/talk/${a.id}`} variant="contained">Talk to this app</Button>}
          <Button component={RouterLink} to={`/apps/${a.id}/agents/new`} variant={a.ready ? "outlined" : "contained"}>New agent</Button>
        </>} />
      <Stack spacing={8}>
        {!a.ready && <Alert severity="warning">Not ready: this app has no orchestrator agent. Add an agent and make it the orchestrator.</Alert>}
        <Box component="section">
          <Typography variant="h2" component="h2" sx={{ mb: 3 }}>Agents</Typography>
          <DataTable label="Agents" columns={columns} rows={sorted} getRowId={(g) => g.id} loading={agents.isLoading}
            empty={<EmptyState compact icon={<GraphicEq />} title="No agents yet" body="Add an orchestrator first; it decides which agent answers each call."
              action={<Button component={RouterLink} to={`/apps/${a.id}/agents/new`} variant="contained">New agent</Button>} />} />
        </Box>
        <SectionCard title="Settings" description="Applies to every agent in this app.">
          <AppForm app={a} />
        </SectionCard>
      </Stack>
    </Box>
  );
}
