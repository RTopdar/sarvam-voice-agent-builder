// Plain-language health verdicts for greeting, end-of-speech and response-gap timing from live calls, with a guide to reading the numbers.
import InfoOutlined from "@mui/icons-material/InfoOutlined";
import Mic from "@mui/icons-material/Mic";
import { Accordion, AccordionDetails, AccordionSummary, Button, IconButton, Paper, Stack, Tooltip, Typography } from "@mui/material";
import ExpandMore from "@mui/icons-material/ExpandMore";
import { Link as RouterLink } from "react-router";
import { EmptyState } from "../../components/EmptyState";
import { StatusChip, type Tone } from "../../components/StatusChip";
import type { LatencyStats } from "../../types/api";
import { RESPONSE_GAP_BUDGET_MS } from "../../lib/constants";
import { useListLatencyQuery } from "./latencyApi";

// Over budget by more than this factor is "too slow"; between the budget and this factor it is "borderline".
const BORDERLINE = 1.25;

/** Response-gap budget in ms: the row's `budget_ms` when the server sent one, else the default. */
export const gapBudget = (r?: LatencyStats) => r?.budget_ms ?? RESPONSE_GAP_BUDGET_MS;

/** Of several models' rows for one stage, the busiest one: it is what callers mostly experience. */
export const busiest = (rows: LatencyStats[], stage: string) =>
  rows.filter((r) => r.stage === stage).sort((a, b) => b.n - a.n)[0];

const METRICS = [
  { stage: "greet", label: "First hello after the call starts", budget: 2000, info: "How long from the call connecting until the agent starts saying hello.", hint: "shorten the greeting or pick a faster voice" },
  { stage: "eos", label: "Time to notice you stopped talking", budget: 1000, info: "How long the agent waits to be sure you finished your sentence before it starts thinking.", hint: "lower the silence wait setting" },
  { stage: "e2e", gap: "first_turn" as const, label: "First reply, wait after you finish your sentence (90% of the time under)", info: "From the moment you stop talking until you hear the reply, for the first thing you say in a call.", hint: "lower the silence wait setting or pick a faster model" },
  { stage: "e2e", gap: "later_turns" as const, label: "Later replies, wait after you finish your sentence (90% of the time under)", info: "The same wait for everything you say after that. This is the number callers feel for most of the call.", hint: "lower the silence wait setting or pick a faster model" },
];

function verdict(ms: number, budget: number, over?: boolean): { tone: Tone; text: string } {
  const target = `target under ${budget / 1000} s`;
  if (over ?? ms > budget * BORDERLINE) return { tone: "error", text: `too slow, ${target}` };
  if (ms > budget) return { tone: "warning", text: `borderline, ${target}` };
  return { tone: "success", text: "OK" };
}

function Guide({ budget }: { budget: number }) {
  return (
    <Accordion disableGutters variant="outlined">
      <AccordionSummary expandIcon={<ExpandMore />}><Typography>What do these numbers mean?</Typography></AccordionSummary>
      <AccordionDetails>
        <Stack spacing={1}>
          <Typography variant="body2"><b>Reading this page.</b> p50 is the typical call: half of calls are faster than this. p90 means 9 out of 10 calls are faster than this. p95 means 19 out of 20.</Typography>
          <Typography variant="body2"><b>Greeting time</b> (first response after call start) is how soon the agent says hello.</Typography>
          <Typography variant="body2"><b>End-of-speech time</b> is how long the agent waits to be sure you stopped talking.</Typography>
          <Typography variant="body2"><b>First reply</b> is the response gap for the first thing you say: from you stopping until you hear the reply begin. It is often slower and is not part of the over-budget check.</Typography>
          <Typography variant="body2"><b>Later replies</b> is the same gap for everything after that. The target is for p90 to stay under {budget / 1000} s, because longer pauses feel like the line went dead.</Typography>
          <Typography variant="body2"><b>Interruptions</b> counts turns where the agent was cut off. An interrupted turn records no timing, so it is left out of the numbers above.</Typography>
        </Stack>
      </AccordionDetails>
    </Accordion>
  );
}

/** Verdict per timing metric for live calls, plus a guide to the numbers. Shows a hint to make a call when there is no data. */
export function HealthSummary({ days }: { days: number }) {
  const { data, isError } = useListLatencyQuery({ source: "live", stage: "", days });
  const rows = data ?? [];
  return (
    <Stack spacing={3}>
      <Paper variant="outlined" sx={{ p: 4 }}>
        <Typography variant="h3" component="h2" sx={{ mb: 2 }}>How is my agent doing?</Typography>
        {isError && <Typography color="error">Could not load call numbers. Check that the server is running, then reload the page.</Typography>}
        {data && rows.length === 0 && (
          <EmptyState compact icon={<Mic />} title="Nothing to show yet" body="No calls yet — press Talk to an agent and have a short chat; numbers appear here after your first call."
            action={<Button component={RouterLink} to="/talk" variant="contained">Talk to an agent</Button>} />
        )}
        {rows.length > 0 && (
          <Stack spacing={2}>
            {METRICS.map((m) => {
              const r = busiest(rows, m.stage);
              const ms = (m.gap ? r?.[m.gap]?.p90 : r?.total_p90) ?? null;
              if (ms === null) return <Typography key={m.label} variant="body2" color="text.secondary">{m.label}: no data yet</Typography>;
              const v = verdict(ms, m.budget ?? gapBudget(r), m.gap === "later_turns" ? r?.over_budget : undefined);
              return (
                <Stack key={m.label} spacing={0.5}>
                  <Stack direction="row" spacing={2} useFlexGap sx={{ alignItems: "center", flexWrap: "wrap" }}>
                    <Typography variant="body2">{m.label}: {(ms / 1000).toFixed(1)} s</Typography>
                    <StatusChip tone={v.tone} label={v.text} />
                    <Tooltip title={m.info}><IconButton size="small" aria-label={`About: ${m.label}. ${m.info}`}><InfoOutlined fontSize="small" /></IconButton></Tooltip>
                  </Stack>
                  {v.tone !== "success" && <Typography variant="caption" color="text.secondary">What to try: {m.hint}.</Typography>}
                </Stack>
              );
            })}
          </Stack>
        )}
      </Paper>
      <Guide budget={gapBudget(busiest(rows, "e2e"))} />
    </Stack>
  );
}
