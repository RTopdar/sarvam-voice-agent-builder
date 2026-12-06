import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import AgentEditorPage from "./AgentEditorPage";

afterEach(() => vi.unstubAllGlobals());
const app = { id: "a1", name: "Bank", slug: "bank", general_instruction: "", default_language: "en-IN", orchestrator_agent_id: null, history_window: 20, is_active: true, agent_count: 0, ready: false };
const agent = {
  id: "g1", app_id: "a1", name: "Billing", slug: "billing", description: "", instructions: "hi", tone: "", languages: ["en-IN"],
  voice: { model: "bulbul:v4-flash", speaker: "simran_en_customer", pitch: 0.1 }, model_name: "m1", model_params: {},
  is_orchestrator: false, source_template_id: null, version: 1, is_active: true, created_at: "x", updated_at: "x",
};
const common = {
  "GET /admin/apps/a1": () => json(app),
  "GET /admin/templates": () => json([{ id: "t1", name: "Polite", kind: "tone", body: "Be polite", description: "" }]),
  "GET /admin/models": () => json([{ id: "m1", display_name: "M1", context_length: 1, supports_tools: true, access: "s", beta: false, reasoning: null, default_parameters: {}, prices: {}, price_known: false, warnings: [], stale: false }]),
  "GET /admin/latency": () => json([]),
  "POST /admin/prompt-preview": () => json({ layers: [], total_tokens: 0, encoding: "o200k_base", estimate: true }),
};
const newAgent = () => renderRoute("/apps/:appId/agents/new", <AgentEditorPage />, "/apps/a1/agents/new");
const existing = () => renderRoute("/apps/:appId/agents/:agentId", <AgentEditorPage />, "/apps/a1/agents/g1");
async function fill(name: string, slug: string) {
  await userEvent.type(await screen.findByLabelText(/^Name/), name);
  await userEvent.type(screen.getByLabelText(/^Slug/), slug);
}

it("agent form blocks invalid slug and shows message", async () => {
  const calls = stubApi({ ...common, "POST /admin/apps/a1/agents": () => json(agent, 201) });
  newAgent();
  await fill("X", "Bad Slug!");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  expect(await screen.findByText(/lowercase letters, digits and hyphens/i)).toBeInTheDocument();
  expect(calls.some((c) => c.key === "POST /admin/apps/a1/agents")).toBe(false);
});

it("server 409 on slug shows field error", async () => {
  stubApi({ ...common, "POST /admin/apps/a1/agents": () => json({ detail: "Agent slug already exists in this app" }, 409) });
  newAgent();
  await fill("X", "dup");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  expect(await screen.findByText("Agent slug already exists in this app")).toBeInTheDocument();
  expect(screen.getByLabelText(/^Slug/)).toBeInvalid();
});

it("server 422 maps onto the field", async () => {
  stubApi({ ...common, "POST /admin/apps/a1/agents": () => json({ detail: [{ loc: ["body", "name"], msg: "name rejected by server", type: "x" }] }, 422) });
  newAgent();
  await fill("X", "ok-slug");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  expect(await screen.findByText("name rejected by server")).toBeInTheDocument();
  expect(screen.getByLabelText(/^Name/)).toBeInvalid();
});

it("v3 voice hides pitch and loudness", async () => {
  stubApi({ ...common, "GET /admin/agents/g1": () => json(agent) });
  existing();
  expect(await screen.findByLabelText("Pitch")).toBeInTheDocument();
  await userEvent.click(screen.getByLabelText("Voice model"));
  await userEvent.click(await screen.findByRole("option", { name: "bulbul:v3" }));
  await waitFor(() => expect(screen.queryByLabelText("Pitch")).toBeNull());
  expect(screen.queryByLabelText("Loudness")).toBeNull();
});

it("make orchestrator calls switch endpoint after confirm", async () => {
  const calls = stubApi({ ...common, "GET /admin/agents/g1": () => json(agent), "POST /admin/apps/a1/orchestrator": () => json({ ...agent, is_orchestrator: true }) });
  existing();
  await userEvent.click(await screen.findByRole("button", { name: /make orchestrator/i }));
  expect(calls.some((c) => c.key === "POST /admin/apps/a1/orchestrator")).toBe(false);
  await userEvent.click(await screen.findByRole("button", { name: /confirm/i }));
  await waitFor(() => expect(calls.find((c) => c.key === "POST /admin/apps/a1/orchestrator")?.body).toBe(JSON.stringify({ agent_id: "g1" })));
});

it("deactivating the orchestrator shows the 409 message", async () => {
  stubApi({ ...common, "GET /admin/agents/g1": () => json({ ...agent, is_orchestrator: true }), "DELETE /admin/agents/g1": () => json({ detail: "Set another orchestrator first" }, 409) });
  existing();
  await userEvent.click(await screen.findByRole("button", { name: /deactivate/i }));
  await userEvent.click(await screen.findByRole("button", { name: /confirm/i }));
  expect(await screen.findByText("Set another orchestrator first")).toBeInTheDocument();
});
