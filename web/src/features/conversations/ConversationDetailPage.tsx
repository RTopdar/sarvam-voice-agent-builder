// One call's detail page: what was said, any handoffs between agents, and per-turn timing and cost.
import { Alert, Box, Paper, Stack, Typography } from "@mui/material";
import { useParams } from "react-router";
import { CardSkeleton } from "../../components/Skeletons";
import { PageHeader } from "../../components/PageHeader";
import { StatCard } from "../../components/StatCard";
import { StatusChip } from "../../components/StatusChip";
import { useGetConversationQuery } from "./conversationsApi";
import { inr, seconds } from "../../lib/format";
import { TurnTable } from "./TurnTable";

/** Route element for one call. Shows a skeleton while loading and an error message if the call cannot be read. */
export default function ConversationDetailPage() {
  const { id = "" } = useParams();
  const { data, isLoading, isError } = useGetConversationQuery(id);
  if (isLoading) return <CardSkeleton rows={4} />;
  if (isError || !data) return <Alert severity="error">Could not load this conversation. It may have been removed; go back to Conversations and pick another, or reload the page.</Alert>;
  const { summary: s, messages, turns, handoffs } = data;
  return (
    <Box>
      <PageHeader title={`Call with ${s.app_name}`}
        description={`Caller ${s.user_id.slice(0, 8)} · ${new Date(s.started_at).toLocaleString()} · ${seconds(s.duration_ms)} · ${inr(s.cost_inr)}`} />
      <Stack spacing={6}>
        <Box sx={{ maxWidth: 360 }}>
          <StatCard label="Interrupted turns" value={String(s.interrupted_turns)}
            footnote="Times the agent was cut off. Interrupted turns record no timing, so their times below are not counted." />
        </Box>
        <Paper variant="outlined" sx={{ p: 4 }}>
          <Typography variant="h3" component="h2" sx={{ mb: 2 }}>What was said</Typography>
          <Stack spacing={2}>
            {messages.map((m) => (
              <Box key={m.id}>
                <Typography variant="caption" color="text.secondary">
                  {m.role === "user" ? "Caller" : (m.agent_name ?? "Agent")}
                  {m.output_tokens != null && ` · ${m.input_tokens ?? 0} in / ${m.output_tokens} out tokens`}
                </Typography>
                <Typography variant="body2">{m.text} {m.interrupted && <StatusChip tone="warning" label="Interrupted" />}</Typography>
              </Box>
            ))}
            {messages.length === 0 && <Typography variant="body2" color="text.secondary">No messages were recorded for this call.</Typography>}
          </Stack>
        </Paper>
        {handoffs.length > 0 && (
          <Paper variant="outlined" sx={{ p: 4 }}>
            <Typography variant="h3" component="h2" sx={{ mb: 2 }}>Handoffs to another agent</Typography>
            <Stack spacing={2}>
              {handoffs.map((h) => (
                <Box key={h.run_id}>
                  <Typography variant="body2">{h.from_agent} to {h.to_agent}{" "}
                    <StatusChip tone={h.confirmed ? "success" : "neutral"} label={h.confirmed ? "Confirmed" : h.confirmed === false ? "Not confirmed" : "Not asked"} /></Typography>
                  <Typography variant="body2" color="text.secondary">{h.issue_summary}</Typography>
                </Box>
              ))}
            </Stack>
          </Paper>
        )}
        <Box>
          <Typography variant="h3" component="h2" sx={{ mb: 2 }}>Timing and cost per turn</Typography>
          <TurnTable turns={turns} />
        </Box>
      </Stack>
    </Box>
  );
}
