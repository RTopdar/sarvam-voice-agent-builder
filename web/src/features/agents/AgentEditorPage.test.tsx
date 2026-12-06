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

it("server 409 not about the slug shows an alert, not a slug error", async () => {
  stubApi({ ...common, "POST /admin/apps/a1/agents": () => json({ detail: "App already has an orchestrator" }, 409) });
  newAgent();
  await fill("X", "ok-slug");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  expect(await screen.findByRole("alert")).toHaveTextContent("App already has an orchestrator");
  expect(screen.getByLabelText(/^Slug/)).toBeValid();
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

const opt = (id: string, reasoning: unknown) => ({ id, display_name: id, context_length: 1, supports_tools: true, access: "s", beta: false, reasoning, default_parameters: {}, prices: {}, price_known: false, warnings: [], stale: false });
const reasoningAgent = { ...agent, model_name: "m-r", model_params: { reasoning_effort: "low" } };
const catalog = (extra: unknown[]) => ({ ...common, "GET /admin/models": () => json([opt("m-r", { can_disable: true, default_on: false, efforts: ["low"], default_effort: "low" }), opt("m-n", null), ...extra]) });

async function switchAndSave(model: string) {
  await userEvent.click(await screen.findByRole("radio", { name: `Select ${model}` }));
  await userEvent.click(screen.getByRole("button", { name: /^save/i }));
}
const patchBody = (calls: { key: string; body: string }[]) => JSON.parse(calls.find((c) => c.key === "PATCH /admin/agents/g1")!.body);

it("switching to a non-reasoning model sends no reasoning_effort", async () => {
  const calls = stubApi({ ...catalog([]), "GET /admin/agents/g1": () => json(reasoningAgent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await switchAndSave("m-n");
  await waitFor(() => expect(patchBody(calls).model_name).toBe("m-n"));
  expect(patchBody(calls).model_params).not.toHaveProperty("reasoning_effort");
});

it("switching to a model whose efforts exclude the saved value drops it", async () => {
  const hi = opt("m-h", { can_disable: true, default_on: false, efforts: ["high"], default_effort: "high" });
  const calls = stubApi({ ...catalog([hi]), "GET /admin/agents/g1": () => json(reasoningAgent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await switchAndSave("m-h");
  await waitFor(() => expect(patchBody(calls).model_name).toBe("m-h"));
  expect(patchBody(calls).model_params).not.toHaveProperty("reasoning_effort");
});

it("create payload includes is_orchestrator when ticked", async () => {
  const calls = stubApi({ ...common, "POST /admin/apps/a1/agents": () => json(agent, 201) });
  newAgent();
  await fill("X", "ok-slug");
  await userEvent.click(screen.getByLabelText("Make this the orchestrator"));
  await userEvent.click(screen.getByRole("button", { name: /^save/i }));
  await waitFor(() => expect(JSON.parse(calls.find((c) => c.key === "POST /admin/apps/a1/agents")!.body).is_orchestrator).toBe(true));
});

it("edit page has no orchestrator checkbox", async () => {
  stubApi({ ...common, "GET /admin/agents/g1": () => json(agent) });
  existing();
  await screen.findByLabelText(/^Name/);
  expect(screen.queryByLabelText("Make this the orchestrator")).toBeNull();
});

async function pickTemplate(extra?: string) {
  await userEvent.click(await screen.findByRole("button", { name: /start instructions from template/i }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Base" }));
  if (extra) await userEvent.type(screen.getByLabelText("Instructions"), extra);
}
const withTemplate = { ...common, "GET /admin/templates": () => json([{ id: "t1", name: "Base", kind: "instructions", body: "Hello", description: "" }]) };
const created = (calls: { key: string; body: string }[]) => JSON.parse(calls.find((c) => c.key === "POST /admin/apps/a1/agents")!.body);

it("unedited template text is sent as empty instructions plus template id", async () => {
  const calls = stubApi({ ...withTemplate, "POST /admin/apps/a1/agents": () => json(agent, 201) });
  newAgent();
  await fill("X", "ok-slug");
  await pickTemplate();
  await userEvent.click(screen.getByRole("button", { name: /^save/i }));
  await waitFor(() => expect(created(calls)).toMatchObject({ instructions: "", instructions_template_id: "t1" }));
});

it("edited template text is sent as is with no template id", async () => {
  const calls = stubApi({ ...withTemplate, "POST /admin/apps/a1/agents": () => json(agent, 201) });
  newAgent();
  await fill("X", "ok-slug");
  await pickTemplate("!");
  await userEvent.click(screen.getByRole("button", { name: /^save/i }));
  await waitFor(() => expect(created(calls)).toMatchObject({ instructions: "Hello!", instructions_template_id: null }));
});

it("save bar is absent while pristine, appears after typing and discard restores", async () => {
  stubApi({ ...common, "GET /admin/agents/g1": () => json(agent) });
  existing();
  await screen.findByLabelText(/^Name/);
  expect(screen.queryByRole("region", { name: "Unsaved changes" })).toBeNull();
  expect(screen.getByRole("complementary", { name: "Token meter" })).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText(/^Name/), "x");
  expect(screen.getByRole("region", { name: "Unsaved changes" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Discard" }));
  expect(screen.queryByRole("region", { name: "Unsaved changes" })).toBeNull();
  expect(screen.getByLabelText(/^Name/)).toHaveValue("Billing");
});

it("after a successful save the save bar hides and discard keeps the saved values", async () => {
  stubApi({ ...common, "GET /admin/agents/g1": () => json(agent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await userEvent.type(await screen.findByLabelText(/^Name/), "x");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(screen.queryByRole("region", { name: "Unsaved changes" })).toBeNull());
  await userEvent.type(screen.getByLabelText(/^Name/), "y");
  await userEvent.click(screen.getByRole("button", { name: "Discard" }));
  expect(screen.getByLabelText(/^Name/)).toHaveValue("Billingx");
});

it("Enter in a field saves", async () => {
  const calls = stubApi({ ...common, "GET /admin/agents/g1": () => json(agent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await userEvent.type(await screen.findByLabelText(/^Name/), "x{Enter}");
  await waitFor(() => expect(calls.some((c) => c.key === "PATCH /admin/agents/g1")).toBe(true));
});

const voice = (speaker: string, label: string, languages: string[]) => ({ speaker, label, languages, style: null });
const voices = [voice("simran_en_customer", "Simran — English, customer", ["en-IN"]), voice("roopa_bn_conversational", "Roopa — Bengali, conversational", ["bn-IN"])];
const withVoices = { ...common, "GET /admin/voices": () => json(voices) };
const speakerOptions = async () => {
  await userEvent.click(await screen.findByLabelText("Speaker"));
  return screen.queryAllByRole("option").map((o) => o.textContent);
};

it("voices appear for the chosen language", async () => {
  stubApi({ ...withVoices, "GET /admin/agents/g1": () => json(agent) });
  existing();
  expect(await speakerOptions()).toEqual(["Simran — English, customer"]);
  expect(screen.getByText("These are the speakers available for English")).toBeInTheDocument();
});

it("changing language changes the list", async () => {
  stubApi({ ...withVoices, "GET /admin/agents/g1": () => json(agent) });
  existing();
  await screen.findByText("These are the speakers available for English");
  await userEvent.click(screen.getByLabelText("Languages"));
  await userEvent.click(await screen.findByRole("option", { name: "Bengali (bn-IN)" }));
  expect(await screen.findByText("These are the speakers available for English and Bengali")).toBeInTheDocument();
  expect(await speakerOptions()).toEqual(["Simran — English, customer", "Roopa — Bengali, conversational"]);
});

it("an unsupported current speaker is kept and flagged", async () => {
  stubApi({ ...withVoices, "GET /admin/agents/g1": () => json({ ...agent, languages: ["bn-IN"] }) });
  existing();
  expect(await screen.findByText("This voice is not available for the selected model or language")).toBeInTheDocument();
  expect(screen.getByLabelText("Speaker")).toHaveValue("Simran — English, customer");
});

it("editing only the name sends no voice, so a stale stored speaker cannot block the save", async () => {
  const calls = stubApi({ ...withVoices, "GET /admin/agents/g1": () => json(agent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await userEvent.type(await screen.findByLabelText(/^Name/), "x");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  await waitFor(() => expect(patchBody(calls).name).toBe("Billingx"));
  expect(patchBody(calls)).not.toHaveProperty("voice");
});

it("changing a voice setting sends the voice", async () => {
  const calls = stubApi({ ...withVoices, "GET /admin/agents/g1": () => json(agent), "PATCH /admin/agents/g1": () => json(agent) });
  existing();
  await userEvent.type(await screen.findByLabelText("Pace"), "1.5");
  await userEvent.click(screen.getByRole("button", { name: /save/i }));
  await waitFor(() => expect(patchBody(calls).voice.pace).toBe(1.5));
});
