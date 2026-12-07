// Create or edit an agent: one react-hook-form for all sections, server error mapping, and the orchestrator and deactivate actions.
import { zodResolver } from "@hookform/resolvers/zod";
import { skipToken } from "@reduxjs/toolkit/query";
import { Alert, Box, Button, Stack } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch, type Control } from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { FormSection } from "../../components/FormSection";
import { FormSkeleton } from "../../components/Skeletons";
import { PageHeader } from "../../components/PageHeader";
import { SaveBar } from "../../components/SaveBar";
import { SectionCard } from "../../components/SectionCard";
import { StatusChip } from "../../components/StatusChip";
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

/** Route element for new and existing agents. It waits for an existing agent to load before showing the form. */
export default function AgentEditorPage() {
  const { appId = "", agentId } = useParams();
  const agent = useGetAgentQuery(agentId ?? skipToken);
  if (agentId && agent.isLoading) return <div aria-label="Loading agent" role="status"><FormSkeleton rows={6} /></div>;
  if (agentId && !agent.data) return <Alert severity="error">{errorMessage(agent.error, "Agent not found")}</Alert>;
  // The key remounts the form when the route moves between agents, so each form starts from its own data.
  return <AgentEditor key={agentId ?? "new"} appId={appId} agent={agent.data} />;
}

/** Watches the prompt fields here so typing does not re-render the whole editor. */
function LiveTokenMeter({ appId, control }: { appId: string; control: Control<AgentForm> }) {
  const [instructions, tone] = useWatch({ control, name: ["instructions", "tone"] });
  return <TokenMeter appId={appId} instructions={instructions} tone={tone} />;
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
  const { control, handleSubmit, setError, setValue, getValues, reset, formState } = useForm<AgentForm>({
    resolver: zodResolver(agentSchema),
    defaultValues: agent ? toForm(agent) : emptyAgent,
  });
  const [saved, setSaved] = useState<AgentForm>(agent ? toForm(agent) : emptyAgent);

  const onSubmit = async (values: AgentForm) => {
    setMessage(null);
    const chosen = models?.find((m) => m.id === values.model_name);
    const reasoning = !chosen || !!chosen.reasoning; // only a known non-reasoning model forbids the effort
    const bodyOf = (id: string) => templates?.find((t) => t.id === id)?.body;
    const res = isNew
      ? await create({ appId, body: toCreate(values, reasoning, bodyOf) })
      : await update({ id: agent.id, body: toUpdate(values, reasoning, !!formState.dirtyFields.voice) });
    if (res.error) {
      // other 409s (e.g. a second orchestrator) are not about the slug field
      const slugTaken = /slug/i.test(errorMessage(res.error, ""));
      const rest = applyServerError(res.error, setError, (p) => AGENT_FIELD_PATHS.has(p), slugTaken ? "slug" : undefined);
      return setMessage(rest ? { severity: "error", text: rest } : null);
    }
    if (isNew) void navigate(`/apps/${appId}`);
    else {
      setSaved(values);
      reset(values);
      setMessage({ severity: "success", text: "Saved" });
    }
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

  const header = agent ? (
    <StatusChip tone={agent.is_orchestrator ? "accent" : "neutral"} label={agent.is_orchestrator ? "Orchestrator" : "Department agent"} dot={false} />
  ) : undefined;
  return (
    <Box sx={{ display: "grid", gridTemplateColumns: { xs: "minmax(0,1fr)", lg: "minmax(0,720px) 300px" }, gap: 8, alignItems: "start" }}>
      <Stack component="form" spacing={8} onSubmit={handleSubmit(onSubmit)} noValidate aria-label="Agent editor" sx={{ minWidth: 0 }}>
        <PageHeader title={`${isNew ? "New agent" : agent.name}${app.data ? ` in ${app.data.name}` : ""}`} status={header} />
        {message && <Alert severity={message.severity}>{message.text}</Alert>}
        <FormSection title="General" description="Who this agent is and when it is chosen."><GeneralSection control={control} isNew={isNew} /></FormSection>
        <FormSection title="Prompt" description="Instructions and tone, layered on top of the app's general instruction.">
          <PromptSection control={control} apply={applyTemplate} />
        </FormSection>
        <FormSection title="Language and voice">
          <LanguageSection control={control} />
          <VoiceSection control={control} onModelChange={(m) => {
            if (m !== "bulbul:v4-flash") { setValue("voice.pitch", null); setValue("voice.loudness", null); }
          }} />
        </FormSection>
        <FormSection title="Model" description="Compare cost and measured latency before choosing.">
          <ModelSection control={control} setModel={(id) => {
            setValue("model_name", id, { shouldDirty: true, shouldValidate: true });
            setValue("model_params.reasoning_effort", effortFor(models?.find((m) => m.id === id), getValues("model_params.reasoning_effort")));
          }} />
          {formState.errors.model_name && <Alert severity="error">{formState.errors.model_name.message}</Alert>}
        </FormSection>
        {agent && (
          <SectionCard tone="danger" title="Danger zone" description="These change how calls are routed.">
            <Stack direction="row" spacing={2}>
              {!agent.is_orchestrator && <Button variant="outlined" onClick={() => setConfirm("orchestrator")}>Make orchestrator</Button>}
              <Button variant="outlined" color="error" onClick={() => setConfirm("deactivate")}>Deactivate</Button>
            </Stack>
          </SectionCard>
        )}
        {/* A new agent has nothing to be dirty against, so its Save is always available. */}
        <SaveBar dirty={isNew || formState.isDirty} saving={formState.isSubmitting} onDiscard={() => reset(saved)} />
      </Stack>
      <LiveTokenMeter appId={appId} control={control} />
      <ConfirmDialog
        open={confirm !== null}
        title={confirm === "orchestrator" ? "Make this agent the orchestrator?" : "Deactivate this agent?"}
        text={confirm === "orchestrator" ? "The current orchestrator becomes a department agent." : "The agent stops being routed to. The orchestrator cannot be deactivated."}
        onConfirm={() => void runAction()} onClose={() => setConfirm(null)} />
    </Box>
  );
}
