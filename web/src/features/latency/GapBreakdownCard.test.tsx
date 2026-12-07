import { screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import { GapBreakdownCard } from "./GapBreakdownCard";
import { HealthSummary } from "./HealthSummary";

afterEach(() => vi.unstubAllGlobals());
const row = (stage: string, p50: number, p90: number, o: object = {}) => ({
  model_id: "pipeline", stage, source: "live", n: 20, ok_rate: 1, ttft_p50: stage === "llm" ? p50 : null, ttft_p90: stage === "llm" ? p90 : null,
  ttft_p95: null, total_p50: p50, total_p90: p90, total_p95: p90, tokens_per_s_p50: null, over_budget: false, ...o,
});
const gap = (p50: number | null, p90: number | null) => ({ n: p50 === null ? 0 : 5, p50, p90, p95: p90 });
const live = [row("greet", 1000, 1200), row("eos", 500, 700), row("stt", 100, 150), row("llm", 300, 400), row("tts", 150, 200), row("e2e", 900, 1400, { over_budget: true, first_turn: gap(1600, 1900), later_turns: gap(800, 1400) })];
const mount = (el: React.ReactNode) => renderRoute("/", el, "/");

it("gap card hidden without live samples", async () => {
  const calls = stubApi({ "GET /admin/latency": () => json([]) });
  mount(<GapBreakdownCard days={7} />);
  await vi.waitFor(() => expect(calls.length).toBeGreaterThan(0));
  expect(screen.queryByText("Later replies (response gap)")).not.toBeInTheDocument();
});

it("gap card splits first and later replies and marks later over budget", async () => {
  stubApi({ "GET /admin/latency": () => json(live) });
  mount(<GapBreakdownCard days={7} />);
  expect(await screen.findByText("First response after call start")).toBeInTheDocument();
  expect(screen.getByText("Time to detect you stopped talking")).toBeInTheDocument();
  expect(screen.getByText("Later replies (response gap)").closest("tr")).toHaveAttribute("data-over-budget", "true");
  expect(screen.getByText("First reply (response gap)").closest("tr")).not.toHaveAttribute("data-over-budget");
  expect(screen.getByText("1900 ms")).toBeInTheDocument();
  expect(screen.getByText("1400 ms")).toBeInTheDocument();
});

it("summary shows plain verdict with text and not colour only", async () => {
  stubApi({ "GET /admin/latency": () => json(live) });
  mount(<HealthSummary days={7} />);
  expect(await screen.findByText(/^Later replies, wait after you finish.*1\.4 s/)).toBeInTheDocument();
  expect(screen.getByText(/^First reply, wait after you finish.*1\.9 s/)).toBeInTheDocument();
  expect(screen.getAllByText(/too slow, target under 1 s/)).toHaveLength(2);
  expect(screen.getByText(/First hello after the call starts/)).toBeInTheDocument();
  expect(screen.getAllByText(/^OK$/).length).toBe(2);
  expect(screen.getAllByText(/lower the silence wait/i).length).toBeGreaterThan(0);
});

it("empty state links to talk page", async () => {
  stubApi({ "GET /admin/latency": () => json([]) });
  mount(<HealthSummary days={7} />);
  expect(await screen.findByText(/No calls yet/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Talk to an agent/ })).toHaveAttribute("href", "/talk");
});

it("p90 explained in words", async () => {
  stubApi({ "GET /admin/latency": () => json([]) });
  mount(<HealthSummary days={7} />);
  expect(await screen.findByText(/9 out of 10 calls are faster than this/)).toBeInTheDocument();
  expect(screen.getByText(/the typical call/)).toBeInTheDocument();
});

it("null first and later gaps say no data yet, never 0", async () => {
  stubApi({ "GET /admin/latency": () => json([row("e2e", 900, 1400, { first_turn: gap(null, null), later_turns: null })]) });
  mount(<><HealthSummary days={7} /><GapBreakdownCard days={7} /></>);
  expect(await screen.findByText(/^First reply, wait after you finish.*: no data yet$/)).toBeInTheDocument();
  expect(screen.getByText(/^Later replies, wait after you finish.*: no data yet$/)).toBeInTheDocument();
  expect(await screen.findByText("First reply (response gap)")).toBeInTheDocument();
  expect(screen.getByText("First reply (response gap)").closest("tr")).toHaveTextContent(/no data yetno data yet/);
  expect(screen.queryByText(/\b0 ms|0\.0 s/)).not.toBeInTheDocument();
});

it("help panel explains each number and that interrupted turns record no timing", async () => {
  stubApi({ "GET /admin/latency": () => json([]) });
  mount(<HealthSummary days={7} />);
  for (const name of ["Greeting time", "End-of-speech time", "First reply", "Later replies", "Interruptions"]) {
    expect(await screen.findByText(name)).toBeInTheDocument();
  }
  expect(screen.getByText(/records no timing/)).toBeInTheDocument();
});

it("uses the budget the API reports instead of the default", async () => {
  stubApi({ "GET /admin/latency": () => json([row("e2e", 900, 1400, { budget_ms: 2000, first_turn: gap(800, 1400), later_turns: gap(800, 2400), over_budget: true })]) });
  mount(<><HealthSummary days={7} /><GapBreakdownCard days={7} /></>);
  expect(await screen.findByText("Over 2 s budget")).toBeInTheDocument();
  expect(screen.getByText("too slow, target under 2 s")).toBeInTheDocument();
  expect(screen.getByText(/^OK$/)).toBeInTheDocument();
});
