// Talk page: pick a ready app, start a voice call, and watch the live transcript and latency numbers.
import GraphicEq from "@mui/icons-material/GraphicEq";
import { Alert, Box, Button, Skeleton, Stack, Typography } from "@mui/material";
import { Link as RouterLink, useNavigate, useParams } from "react-router";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { StatusChip } from "../../components/StatusChip";
import { errorMessage } from "../../lib/apiError";
import { useListAgentsQuery } from "../agents/agentsApi";
import { useListAppsQuery } from "../apps/appsApi";
import { AppPicker } from "./AppPicker";
import { CallControls } from "./CallControls";
import { LatencyStrip, NumbersHelp } from "./TurnChips";
import { TranscriptPane } from "./TranscriptPane";
import { useCall } from "./useCall";

const STEPS = ["1 Pick an app", "2 Allow the microphone", "3 Press Start and speak"];

/** Route element for the talk page. It works with or without an app id in the URL. */
export default function TalkPage() {
  const { appId = "" } = useParams();
  const navigate = useNavigate();
  const apps = useListAppsQuery();
  const agents = useListAgentsQuery(appId, { skip: !appId });
  const c = useCall(appId);
  const list = apps.data ?? [];
  const ready = list.filter((a) => a.ready);
  const chosen = ready.find((a) => a.id === appId);
  const inCall = c.call.status !== "idle" && c.call.status !== "error";
  const speakerName = c.speaker?.name ?? agents.data?.find((a) => a.id === c.speaker?.id)?.name;

  let body;
  if (apps.isLoading) body = <Skeleton variant="rounded" height={240} />;
  else if (apps.isError) body = <Alert severity="error">{errorMessage(apps.error)}</Alert>;
  else if (ready.length === 0) {
    const target = list[0];
    body = (
      <EmptyState icon={<GraphicEq />} title="No app is ready to talk yet"
        body="An app needs one orchestrator agent, the one that answers first, before you can call it."
        action={<Button variant="contained" component={RouterLink} to={target ? `/apps/${target.id}` : "/apps?new=1"}>
          {target ? `Open ${target.name} and add an orchestrator` : "Create an app"}</Button>}
        secondary={<Button component={RouterLink} to="/apps">See all apps</Button>} />
    );
  } else {
    body = (
      <Stack spacing={5}>
        <AppPicker apps={list} appId={chosen ? appId : ""} disabled={inCall} agents={agents.data ?? []} speakingId={c.speaker?.id}
          onPick={(id) => void navigate(`/talk/${id}`)} />
        <Alert severity="info" role="note">Use headphones: speakers let the agent hear itself and interrupt.</Alert>
        <CallControls call={c.call} phase={c.phase} level={c.level} notice={c.notice} elapsed={c.elapsed} maxCallS={c.maxCallS}
          canStart={!!chosen && !inCall} startHint="Pick an app above to enable Start." onStart={() => void c.start()} onEnd={c.end} />
        {inCall && (
          <Typography variant="body2" aria-live="off">
            Now talking: <strong>{c.phase === "speaking" ? (speakerName ?? "Agent") : c.callerTalking ? "You" : "Nobody"}</strong>
          </Typography>
        )}
        <TranscriptPane transcript={c.transcript} agents={agents.data ?? []} />
        <LatencyStrip latest={c.transcript.latest} />
        <NumbersHelp />
      </Stack>
    );
  }
  return (
    <Box>
      <PageHeader title="Talk to an agent" description="Try an app by voice, right from your browser."
        status={inCall ? <StatusChip tone="success" label="On a call" /> : undefined} />
      <Stack direction="row" component="ol" aria-label="Steps" sx={{ gap: 4, flexWrap: "wrap", listStyle: "none", p: 0, mb: 5 }}>
        {STEPS.map((s) => <Typography key={s} component="li" variant="body2" color="text.secondary">{s}</Typography>)}
      </Stack>
      {body}
    </Box>
  );
}
