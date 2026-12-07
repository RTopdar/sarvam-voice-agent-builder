import type { ServerEvent } from "./callEvents";
import { emptyTranscript, transcriptReducer, type TranscriptState } from "./transcriptReducer";

const run = (evs: ServerEvent[]): TranscriptState => evs.reduce(transcriptReducer, emptyTranscript);
const T = "t1", A = "a1";
const delta = (text: string, agent = A, turn = T): ServerEvent => ({ type: "agent.text.delta", turn_id: turn, agent_id: agent, text });

it("partial replaces previous partial", () => {
  const s = run([
    { type: "transcript.partial", utterance_id: 1, text: "hel" },
    { type: "transcript.partial", utterance_id: 1, text: "hello" },
  ]);
  expect(s.partial).toBe("hello");
  expect(s.items).toEqual([]);
});

it("final appends and clears partial", () => {
  const s = run([
    { type: "transcript.partial", utterance_id: 1, text: "hel" },
    { type: "transcript.final", utterance_id: 1, text: "hello", language: "en-IN" },
  ]);
  expect(s.partial).toBeNull();
  expect(s.items).toMatchObject([{ kind: "caller", text: "hello" }]);
});

it("agent deltas concatenate per turn and agent", () => {
  const s = run([delta("Hi"), delta(" there"), delta("Bye", "a2"), delta("!", A, "t2")]);
  expect(s.items).toMatchObject([{ text: "Hi there" }, { text: "Bye" }, { text: "!" }]);
});

it("handoff inserts banner with from, to and announcement", () => {
  const s = run([
    { type: "handoff", turn_id: T, from_agent: { id: "a1", name: "Front" }, to_agent: { id: "a2", name: "Billing" }, announcement: "Transferring" },
  ]);
  expect(s.items).toEqual([{ kind: "handoff", from: "Front", to: "Billing", announcement: "Transferring" }]);
});

it("turn.done attaches cost and latency; barge_in marks interrupted", () => {
  const s = run([
    delta("Hi"),
    { type: "audio.stop", turn_id: T, reason: "barge_in" },
    { type: "turn.done", turn_id: T, usage: [], cost_inr: "0.12", latency: { eos_ms: 5 }, interrupted: true },
  ]);
  expect(s.items[0]).toMatchObject({ interrupted: true, done: { cost_inr: "0.12", latency: { eos_ms: 5 }, usage: [] } });
});

it("turn.done for a turn with no agent text still surfaces its cost", () => {
  const s = run([{ type: "turn.done", turn_id: "t9", cost_inr: "0.1", latency: {}, usage: [], interrupted: false }]);
  expect(s.items).toHaveLength(1);
  expect(s.items[0]).toMatchObject({ kind: "agent", turnId: "t9", text: "", done: { cost_inr: "0.1" } });
});

it("turn.done clears a stale partial", () => {
  const s = run([
    { type: "transcript.partial", utterance_id: 1, text: "stale" },
    { type: "turn.done", turn_id: "t1", cost_inr: null, latency: {}, usage: [], interrupted: false },
  ]);
  expect(s.partial).toBeNull();
});

it("latest keeps each timing's newest value and its identity across deltas", () => {
  const done = (turn: string, latency: object): ServerEvent => ({ type: "turn.done", turn_id: turn, cost_inr: null, latency, usage: [], interrupted: false });
  const s = run([done("t1", { greet_ms: 700, gap_ms: 900 }), done("t2", { greet_ms: null, gap_ms: 800 })]);
  expect(s.latest).toEqual({ greet_ms: 700, gap_ms: 800 });
  expect(transcriptReducer(s, delta("x", A, "t3")).latest).toBe(s.latest);
  expect(transcriptReducer(s, { type: "transcript.final", utterance_id: 1, text: "hi", language: null }).latest).toBe(s.latest);
});
