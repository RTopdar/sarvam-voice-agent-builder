import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import LatencyPage from "./LatencyPage";
import { ProbeDialog } from "./ProbeDialog";

afterEach(() => vi.unstubAllGlobals());
const row = (o: object) => ({
  model_id: "m1", stage: "llm", source: "probe", n: 10, ok_rate: 0.9, ttft_p50: 300, ttft_p90: 450, ttft_p95: 500,
  total_p50: 900, total_p90: 1100, total_p95: 1200, tokens_per_s_p50: 42.5, over_budget: false, ...o,
});
const rows = [
  row({}), row({ model_id: "m2", ttft_p50: 200, ttft_p90: 800, ttft_p95: 900 }),
  row({ model_id: "pipeline", stage: "e2e", source: "live", total_p90: 1500, over_budget: true, ttft_p50: null, ttft_p90: null, ttft_p95: null,
    first_turn: { n: 2, p50: 1700, p90: 1900, p95: 1900 }, later_turns: { n: 8, p50: 800, p90: 1300, p95: 1400 } }),
];
const mount = () => renderRoute("/", <LatencyPage />, "/");
const base = { "GET /admin/latency/series": () => json([]) };

it("over-budget e2e row is highlighted", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json(rows) });
  mount();
  const cell = await screen.findByText("pipeline");
  expect(cell.closest("tr")).toHaveAttribute("data-over-budget", "true");
  expect(screen.getByText("Later replies gap p90").closest("[data-over-budget]")).toHaveAttribute("data-over-budget", "true");
});

it("table renders p50/p90/p95 and ok rate", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([rows[0]]) });
  mount();
  const tr = (await screen.findByRole("table", { name: "Latency" })).querySelectorAll("tbody tr")[0] as HTMLElement;
  for (const t of ["300 ms", "450 ms", "500 ms", "90%", "42.5"]) expect(within(tr).getByText(t)).toBeInTheDocument();
});

it("p90 column rendered", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([rows[0]]) });
  mount();
  expect(await screen.findByRole("columnheader", { name: "TTFT p90" })).toBeInTheDocument();
  expect(screen.getByRole("columnheader", { name: "Total p90" })).toBeInTheDocument();
});

it("summary shows best p50 and worst p90", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json(rows) });
  mount();
  expect(await screen.findByText("200")).toHaveClass("num");
  expect(screen.getByText("800")).toBeInTheDocument();
});

it("empty state shown with no samples", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([]) });
  mount();
  expect(await screen.findByText(/numbers appear after you make a call from talk to an agent/i)).toBeInTheDocument();
  expect(screen.getByText(/not vendor-advertised numbers/)).toBeInTheDocument();
});

it("chart handles empty series", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([rows[0]]) });
  mount();
  expect(await screen.findByText(/No TTFT samples for m1/)).toBeInTheDocument();
});

const models = Array.from({ length: 6 }, (_, i) => ({ id: `mod${i}`, display_name: `mod${i}`, prices: {}, price_known: false, warnings: [], stale: false, reasoning: null }));
const probeStub = (status: number, detail: string) =>
  stubApi({ "GET /admin/models": () => json(models), "POST /admin/latency/probe": () => json({ detail }, status) });
const mountProbe = () => renderRoute("/", <ProbeDialog onClose={() => undefined} />, "/");

it("probe dialog caps selection at five models", async () => {
  stubApi({ "GET /admin/models": () => json(models) });
  mountProbe();
  for (let i = 0; i < 5; i++) await userEvent.click(await screen.findByLabelText(`mod${i}`));
  expect(screen.getByLabelText("mod5")).toBeDisabled();
  expect(screen.getByLabelText("mod0")).toBeEnabled();
  expect(screen.getByText(/costs a few paise per run/i)).toBeInTheDocument();
});

it("probe 409 and 503 messages shown", async () => {
  probeStub(409, "A probe is already running");
  mountProbe();
  await userEvent.click(await screen.findByLabelText("mod0"));
  await userEvent.click(screen.getByRole("button", { name: "Run probe" }));
  expect(await screen.findByText("A probe is already running")).toBeInTheDocument();
  probeStub(503, "SARVAM_API_KEY not configured");
  await userEvent.click(screen.getByRole("button", { name: "Run probe" }));
  expect(await screen.findByText("SARVAM_API_KEY not configured")).toBeInTheDocument();
});

const pickAndRun = async () => {
  await userEvent.click(await screen.findByLabelText("mod0"));
  await userEvent.click(screen.getByRole("button", { name: "Run probe" }));
};

it("probe success shows the results table", async () => {
  stubApi({ "GET /admin/models": () => json(models), "POST /admin/latency/probe": () => json([row({ model_id: "mod0", n: 3 })]) });
  mountProbe();
  await pickAndRun();
  const table = await screen.findByRole("table", { name: "Probe results" });
  expect(within(table).getByText("mod0")).toBeInTheDocument();
});

it("pending probe disables run, shows progress and stays closable", async () => {
  stubApi({ "GET /admin/models": () => json(models), "POST /admin/latency/probe": () => new Promise<Response>(() => undefined) });
  mountProbe();
  await pickAndRun();
  expect(await screen.findByRole("status")).toHaveTextContent(/several minutes/);
  expect(screen.getByRole("button", { name: "Probing..." })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Run in background / Close" })).toBeEnabled();
});

it.each(["0", "11"])("runs value %s is rejected", async (v) => {
  stubApi({ "GET /admin/models": () => json(models) });
  mountProbe();
  await userEvent.click(await screen.findByLabelText("mod0"));
  const input = screen.getByLabelText("Runs per model");
  await userEvent.clear(input);
  await userEvent.type(input, v);
  expect(screen.getByRole("button", { name: "Run probe" })).toBeDisabled();
  expect(screen.getByText(/whole number from 1 to 10/)).toBeInTheDocument();
});

it("a probe invalidates Latency so the list refetches", async () => {
  const calls = stubApi({
    ...base, "GET /admin/latency": () => json([rows[0]]), "GET /admin/models": () => json(models),
    "POST /admin/latency/probe": () => json([row({ model_id: "mod0" })]),
  });
  mount();
  await screen.findByRole("table", { name: "Latency" });
  const before = calls.filter((c) => c.key === "GET /admin/latency").length;
  await userEvent.click(screen.getByRole("button", { name: "Run probe" }));
  await pickAndRun();
  await vi.waitFor(() => expect(calls.filter((c) => c.key === "GET /admin/latency").length).toBeGreaterThan(before));
});

it("null percentiles render a dash", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([row({ ttft_p50: null, ttft_p90: null, ttft_p95: null, tokens_per_s_p50: null })]) });
  mount();
  const tr = (await screen.findByRole("table", { name: "Latency" })).querySelectorAll("tbody tr")[0] as HTMLElement;
  expect(within(tr).getAllByText("-")).toHaveLength(4);
});

it("response gap cards say no data yet without e2e rows", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json([rows[0]]) });
  mount();
  expect(await screen.findAllByText("No data yet")).toHaveLength(2);
});

it("over-budget gap card says so in text, not only colour", async () => {
  stubApi({ ...base, "GET /admin/latency": () => json(rows) });
  mount();
  expect(await screen.findByText("1300")).toBeInTheDocument();
  expect(screen.getByText("1900")).toBeInTheDocument();
  expect(screen.getByText("Over budget")).toBeInTheDocument();
  expect(screen.getByText("Later replies over budget")).toBeInTheDocument();
});

it("chart with data does not show the empty message", async () => {
  const calls = stubApi({ "GET /admin/latency": () => json([rows[0]]), "GET /admin/latency/series": () => json([{ day: "2026-12-01", ttft_p50: 300, ttft_p95: 500, n: 4 }]) });
  mount();
  expect(await screen.findByText(/ignores the Source filter/)).toBeInTheDocument();
  expect(calls.some((c) => c.key === "GET /admin/latency/series")).toBe(true);
  expect(screen.queryByText(/No TTFT samples/)).not.toBeInTheDocument();
});

it("chart offers a table alternative", async () => {
  stubApi({ "GET /admin/latency": () => json([rows[0]]), "GET /admin/latency/series": () => json([{ day: "2026-12-01", ttft_p50: 300, ttft_p95: 500, n: 4 }]) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Show as table" }));
  const table = screen.getByRole("table", { name: "TTFT per day" });
  expect(within(table).getByText("2026-12-01")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Show as chart" }));
  expect(screen.queryByRole("table", { name: "TTFT per day" })).toBeNull();
});

it("days presets are a toggle group; 7 days is the default", async () => {
  stubApi({ "GET /admin/latency": () => json([rows[0]]), "GET /admin/latency/series": () => json([]) });
  mount();
  await screen.findByRole("table", { name: "Latency" });
  expect(screen.getByRole("button", { name: "Last 7 days" })).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(screen.getByRole("button", { name: "Last 30 days" }));
  expect(screen.getByRole("button", { name: "Last 30 days" })).toHaveAttribute("aria-pressed", "true");
});
