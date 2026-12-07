import { screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import ConversationDetailPage from "./ConversationDetailPage";
import ConversationsPage from "./ConversationsPage";

afterEach(() => vi.unstubAllGlobals());
const summary = (o: object) => ({
  id: "c1", app_id: "a1", app_name: "Support", user_id: "u-1234", started_at: "2026-12-06T10:00:00Z", ended_at: null,
  ended_reason: null, duration_ms: 65000, turns: 3, interrupted_turns: 1, handoff_count: 1, cost_inr: "1.5", price_known: true, ...o,
});
const lat = { eos_ms: 300, stt_ms: 120, llm_ttft_ms: 450, tts_ttfb_ms: 200, gap_ms: 1070, greet_ms: null };
const detail = {
  summary: summary({}),
  messages: [
    { id: "m1", role: "user", agent_name: null, text: "hello there", interrupted: false, input_tokens: null, output_tokens: null, reasoning_tokens: null, created_at: "2026-12-06T10:00:01Z" },
    { id: "m2", role: "assistant", agent_name: "Billing", text: "Hi, how can I help", interrupted: true, input_tokens: 40, output_tokens: 12, reasoning_tokens: null, created_at: "2026-12-06T10:00:02Z" },
  ],
  turns: [
    { id: "t0", index: 0, kind: "greeting", interrupted: false, latency: { ...lat, eos_ms: null, stt_ms: null, gap_ms: null, greet_ms: 900 }, usage: [], cost_inr: "0.1" },
    { id: "t1", index: 1, kind: "reply", interrupted: true, latency: lat, usage: [{ stage: "llm", model_id: "m", units: {}, cost_inr: "0.2", estimated: false }, { stage: "tts", model_id: "m", units: {}, cost_inr: null, estimated: false }], cost_inr: null },
  ],
  handoffs: [{ run_id: "r1", from_agent: "Orchestrator", to_agent: "Billing", issue_summary: "Wrong invoice", announcement: "Connecting you", confirmed: true }],
};
const apps = [{ id: "a1", name: "Support" }];

it("list shows computed cost and price unknown", async () => {
  stubApi({
    "GET /admin/conversations": () => json([summary({}), summary({ id: "c2", cost_inr: null, price_known: false })]),
    "GET /admin/apps": () => json(apps), "GET /admin/latency": () => json([]),
  });
  renderRoute("/", <ConversationsPage />, "/");
  expect(await screen.findByText("₹1.5000")).toBeInTheDocument();
  expect(screen.getByText("price unknown")).toBeInTheDocument();
});

it("detail shows handoff and interrupted tags", async () => {
  stubApi({ "GET /admin/conversations/c1": () => json(detail) });
  renderRoute("/conversations/:id", <ConversationDetailPage />, "/conversations/c1");
  expect(await screen.findByText("Wrong invoice")).toBeInTheDocument();
  expect(screen.getByText("Confirmed")).toBeInTheDocument();
  expect(screen.getAllByText("Interrupted").length).toBeGreaterThan(0);
  expect(screen.getByText("Interrupted turns").parentElement).toHaveTextContent("Interrupted turns1");
  expect(screen.getByText(/record no timing/)).toBeInTheDocument();
});

it("turn table shows gap decomposition", async () => {
  stubApi({ "GET /admin/conversations/c1": () => json(detail) });
  renderRoute("/conversations/:id", <ConversationDetailPage />, "/conversations/c1");
  const table = await screen.findByRole("table", { name: "Turns" });
  for (const h of ["Greeting", "End of speech", "Speech to text", "LLM first word", "Voice first sound", "Response gap"]) {
    expect(within(table).getByRole("columnheader", { name: h })).toBeInTheDocument();
  }
  expect(within(table).getByText("900 ms")).toBeInTheDocument();
  expect(within(table).getByText("1070 ms")).toBeInTheDocument();
  expect(within(table).getByText(/tts: price unknown/)).toBeInTheDocument();
});

it("shows an actionable error", async () => {
  stubApi({ "GET /admin/conversations/c1": () => json({ detail: "boom" }, 500) });
  renderRoute("/conversations/:id", <ConversationDetailPage />, "/conversations/c1");
  expect(await screen.findByText(/Could not load this conversation/, {}, { timeout: 5000 })).toBeInTheDocument();
}, 10000);

it("list has an interruption count column", async () => {
  stubApi({ "GET /admin/conversations": () => json([summary({ interrupted_turns: 7 })]), "GET /admin/apps": () => json(apps), "GET /admin/latency": () => json([]) });
  renderRoute("/", <ConversationsPage />, "/");
  const table = await screen.findByRole("table", { name: "Conversations" });
  expect(within(table).getByRole("columnheader", { name: "Interruptions" })).toBeInTheDocument();
  expect(await within(table).findByText("7")).toBeInTheDocument();
});
