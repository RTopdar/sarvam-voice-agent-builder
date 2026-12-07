import type { TurnLatency, UsageItem } from "../../types/api";
import type { ServerEvent } from "./callEvents";

export interface TurnSummary { cost_inr: string | null; latency: TurnLatency; usage: UsageItem[] }
export type TranscriptItem =
  | { kind: "caller"; text: string; language: string | null }
  | { kind: "agent"; turnId: string; agentId: string; text: string; interrupted: boolean; done?: TurnSummary }
  | { kind: "handoff"; from: string; to: string; announcement: string };
/** `latest` holds the newest value of each timing; its identity only changes on turn.done, so LatencyStrip stays memoised. */
export interface TranscriptState { items: TranscriptItem[]; partial: string | null; latest: TurnLatency }

export const emptyTranscript: TranscriptState = { items: [], partial: null, latest: {} };

const mapAgent = (items: TranscriptItem[], turnId: string, f: (a: Extract<TranscriptItem, { kind: "agent" }>) => TranscriptItem) =>
  items.map((it) => (it.kind === "agent" && it.turnId === turnId ? f(it) : it));

export function transcriptReducer(state: TranscriptState, ev: ServerEvent): TranscriptState {
  switch (ev.type) {
    case "transcript.partial":
      return { ...state, partial: ev.text };
    case "transcript.final":
      return { ...state, items: [...state.items, { kind: "caller", text: ev.text, language: ev.language }], partial: null };
    case "agent.text.delta": {
      // Deltas keep their own whitespace: concatenate verbatim.
      const i = state.items.findIndex((it) => it.kind === "agent" && it.turnId === ev.turn_id && it.agentId === ev.agent_id);
      const cur = state.items[i];
      if (cur?.kind === "agent") {
        return { ...state, items: state.items.map((it, j) => (j === i ? { ...cur, text: cur.text + ev.text } : it)) };
      }
      const bubble: TranscriptItem = { kind: "agent", turnId: ev.turn_id, agentId: ev.agent_id, text: ev.text, interrupted: false };
      return { ...state, items: [...state.items, bubble] };
    }
    case "handoff":
      return {
        ...state,
        items: [...state.items, { kind: "handoff", from: ev.from_agent.name, to: ev.to_agent.name, announcement: ev.announcement }],
      };
    case "audio.stop":
      return ev.reason === "barge_in" ? { ...state, items: mapAgent(state.items, ev.turn_id, (a) => ({ ...a, interrupted: true })) } : state;
    case "turn.done": {
      const last = state.items.findLastIndex((it) => it.kind === "agent" && it.turnId === ev.turn_id);
      const cur = state.items[last];
      const done = { cost_inr: ev.cost_inr, latency: ev.latency, usage: ev.usage };
      const latest = { ...state.latest, ...Object.fromEntries(Object.entries(ev.latency).filter(([, v]) => v != null)) };
      if (cur?.kind !== "agent") {
        // A turn that produced no text (e.g. empty reply) still has a cost worth showing.
        const empty: TranscriptItem = { kind: "agent", turnId: ev.turn_id, agentId: "", text: "", interrupted: false, done };
        return { items: [...state.items, empty], partial: null, latest };
      }
      return { partial: null, latest, items: state.items.map((it, j) => (j === last ? { ...cur, done } : it)) };
    }
    default:
      return state;
  }
}
