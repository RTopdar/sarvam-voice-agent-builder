// Per-turn timing and cost table on the conversation detail page. Interrupted turns are flagged because they record no timing.
import { DataTable, type Column } from "../../components/DataTable";
import { StatusChip } from "../../components/StatusChip";
import { formatMs, inr } from "../../lib/format";
import type { TurnRead } from "./conversationsApi";

const stageCosts = (t: TurnRead) =>
  t.usage.length ? t.usage.map((u) => `${u.stage}: ${inr(u.cost_inr)}`).join(", ") : inr(t.cost_inr);

const cols: Column<TurnRead>[] = [
  { key: "index", header: "Turn", numeric: true, render: (t) => (t.interrupted ? <>{t.index} <StatusChip tone="warning" label="Interrupted" /></> : t.index) },
  { key: "greet", header: "Greeting", numeric: true, render: (t) => formatMs(t.latency.greet_ms) },
  { key: "eos", header: "End of speech", numeric: true, render: (t) => formatMs(t.latency.eos_ms) },
  { key: "stt", header: "Speech to text", numeric: true, render: (t) => formatMs(t.latency.stt_ms) },
  { key: "llm", header: "LLM first word", numeric: true, render: (t) => formatMs(t.latency.llm_ttft_ms) },
  { key: "tts", header: "Voice first sound", numeric: true, render: (t) => formatMs(t.latency.tts_ttfb_ms) },
  { key: "gap", header: "Response gap", numeric: true, render: (t) => formatMs(t.latency.gap_ms) },
  { key: "cost", header: "Cost per step", render: stageCosts },
];

/** Per-turn table for one call. The cost column lists each stage's cost when usage rows exist. */
export const TurnTable = ({ turns }: { turns: TurnRead[] }) => (
  <DataTable label="Turns" dense columns={cols} rows={turns} getRowId={(t) => t.id} />
);
