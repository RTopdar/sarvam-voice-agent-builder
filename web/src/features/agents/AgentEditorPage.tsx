import { zodResolver } from "@hookform/resolvers/zod";
import { skipToken } from "@reduxjs/toolkit/query";
import { Alert, Box, Button, Chip, CircularProgress, Divider, Stack, Typography } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { ConfirmDialog } from "../../lib/ConfirmDialog";
import { applyServerError, errorMessage } from "../../lib/apiError";
import type { Agent, TemplateKind } from "../../types/api";
import { useGetAppQuery } from "../apps/appsApi";
import { useListModelsQuery } from "../models/modelsApi";
import { useListTemplatesQuery } from "../templates/templatesApi";
import { TokenMeter } from "../prompt/TokenMeter";
import {
  AGENT_FIELD_PATHS, agentSchema, effortFor, emptyAgent, toCreate, toForm, toUpdate, type AgentForm,
} from "./agentSchema";
import {
  useCreateAgentMutation, useDeactivateAgentMutation, useGetAgentQuery, useSwitchOrchestratorMutation, useUpdateAgentMutation,
} from "./agentsApi";
import { GeneralSection } from "./sections/GeneralSection";
import { ModelSection } from "./sections/ModelSection";
import { PromptSection } from "./sections/PromptSection";
import { LanguageSection, VoiceSection } from "./sections/VoiceSection";

export default function AgentEditorPage() {
  const { appId = "", agentId } = useParams();
  const agent = useGetAgentQuery(agentId ?? skipToken);
  if (agentId && agent.isLoading) return <CircularProgress aria-label="Loading agent" />;
  if (agentId && !agent.data) return <Alert severity="error">{errorMessage(agent.error, "Agent not found")}</Alert>;
  return <AgentEditor key={agentId ?? "new"} appId={appId} agent={agent.data} />;
}

function AgentEditor({ appId, agent }: { appId: string; agent?: Agent }) {
  const navigate = useNavigate();
  const isNew = !agent;
  const app = useGetAppQuery(appId);
  const [create] = useCreateAgentMutation();
  const [update] = useUpdateAgentMutation();
  const [deactivate] = useDeactivateAgentMutation();
  const [switchOrch] = useSwitchOrchestratorMutation();
  const [message, setMessage] = useState<{ severity: "error" | "success"; text: string } | null>(null);
  const [confirm, setConfirm] = useState<"orchestrator" | "deactivate" | null>(null);

  const models = useListModelsQuery().data;
  const templates = useListTemplatesQuery().data;
  const { control, handleSubmit, setError, setValue, getValues, formState } = useForm<AgentForm>({
    resolver: zodResolver(agentSchema),
    defaultValues: agent ? toForm(agent) : emptyAgent,
  });
  const [instructions, tone] = useWatch({ control, name: ["instructions", "tone"] });

  const onSubmit = async (values: AgentForm) => {
    setMessage(null);
    const chosen = models?.find((m) => m.id === values.model_name);
    const reasoning = !chosen || !!chosen.reasoning; // only a known non-reasoning model forbids the effort
    const bodyOf = (id: string) => templates?.find((t) => t.id === id)?.body;
    const res = isNew
      ? await create({ appId, body: toCreate(values, reasoning, bodyOf) })
      : await update({ id: agent.id, body: toUpdate(values, reasoning) });
    if (res.error) {
      // other 409s (e.g. a second orchestrator) are not about the slug field
      const slugTaken = /slug/i.test(errorMessage(res.error, ""));
      const rest = applyServerError(res.error, setError, (p) => AGENT_FIELD_PATHS.has(p), slugTaken ? "slug" : undefined);
      return setMessage(rest ? { severity: "error", text: rest } : null);
    }
    if (isNew) void navigate(`/apps/${appId}`);
    else setMessage({ severity: "success", text: "Saved" });
  };

  const applyTemplate = (kind: TemplateKind, id: string, body: string) => {
    setValue(kind, body, { shouldDirty: true, shouldValidate: true });
    setValue(`${kind}_template_id`, id);
  };

  const runAction = async () => {
    if (!agent) return;
    const action = confirm;
    setConfirm(null);
    const res = action === "orchestrator" ? await switchOrch({ appId, agentId: agent.id }) : await deactivate(agent.id);
    if (res.error) return setMessage({ severity: "error", text: errorMessage(res.error) });
    if (action === "deactivate") void navigate(`/apps/${appId}`);
    else setMessage({ severity: "success", text: "This agent is now the orchestrator" });
  };

  return (
    <Box sx={{ display: "grid", gridTemplateColumns: { md: "1fr 280px" }, gap: 3 }}>
      <Stack component="form" spacing={3} onSubmit={handleSubmit(onSubmit)} noValidate aria-label="Agent editor">
        <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
          <Typography variant="h4" component="h1" sx={{ flexGrow: 1 }}>
            {isNew ? "New agent" : agent.name}{app.data && ` in ${app.data.name}`}
          </Typography>
          {agent && (agent.is_orchestrator ? <Chip color="primary" label="Orchestrator" /> : <Chip label="Department agent" />)}
          {agent && !agent.is_orchestrator && <Button onClick={() => setConfirm("orchestrator")}>Make orchestrator</Button>}
          {agent && <Button color="error" onClick={() => setConfirm("deactivate")}>Deactivate</Button>}
        </Stack>
        {message && <Alert severity={message.severity}>{message.text}</Alert>}
        <GeneralSection control={control} isNew={isNew} />
        <Divider />
        <PromptSection control={control} apply={applyTemplate} />
        <Divider />
        <LanguageSection control={control} />
        <VoiceSection control={control} onModelChange={(m) => {
          if (m !== "bulbul:v4-flash") { setValue("voice.pitch", null); setValue("voice.loudness", null); }
        }} />
        <Divider />
        <ModelSection control={control} setModel={(id) => {
          setValue("model_name", id, { shouldDirty: true, shouldValidate: true });
          setValue("model_params.reasoning_effort", effortFor(models?.find((m) => m.id === id), getValues("model_params.reasoning_effort")));
        }} />
        {formState.errors.model_name && <Alert severity="error">{formState.errors.model_name.message}</Alert>}
        <Box><Button type="submit" variant="contained" disabled={formState.isSubmitting}>Save</Button></Box>
      </Stack>
      <TokenMeter appId={appId} instructions={instructions} tone={tone} />
      <ConfirmDialog
        open={confirm !== null}
        title={confirm === "orchestrator" ? "Make this agent the orchestrator?" : "Deactivate this agent?"}
        text={confirm === "orchestrator" ? "The current orchestrator becomes a department agent." : "The agent stops being routed to. The orchestrator cannot be deactivated."}
        onConfirm={() => void runAction()} onClose={() => setConfirm(null)} />
    </Box>
  );
}
