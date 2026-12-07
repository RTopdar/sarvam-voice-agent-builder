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
const live = [row("greet", 1000, 1200), row("eos", 500, 700), row("stt", 100, 150), row("llm", 300, 400), row("tts", 150, 200), row("e2e", 900, 1400, { over_budget: true })];
const mount = (el: React.ReactNode) => renderRoute("/", el, "/");

it("gap card hidden without live samples", async () => {
  const calls = stubApi({ "GET /admin/latency": () => json([]) });
  mount(<GapBreakdownCard days={7} />);
  await vi.waitFor(() => expect(calls.length).toBeGreaterThan(0));
  expect(screen.queryByText("Response gap")).not.toBeInTheDocument();
});

it("gap card marks e2e p90 over budget", async () => {
  stubApi({ "GET /admin/latency": () => json(live) });
  mount(<GapBreakdownCard days={7} />);
  expect(await screen.findByText("First response after call start")).toBeInTheDocument();
  expect(screen.getByText("Time to detect you stopped talking")).toBeInTheDocument();
  expect(screen.getByText("Response gap").closest("tr")).toHaveAttribute("data-over-budget", "true");
  expect(screen.getByText("1400 ms")).toBeInTheDocument();
});

it("summary shows plain verdict with text and not colour only", async () => {
  stubApi({ "GET /admin/latency": () => json(live) });
  mount(<HealthSummary days={7} />);
  expect(await screen.findByText(/Wait after you finish your sentence/)).toBeInTheDocument();
  expect(screen.getByText(/1\.4 s/)).toBeInTheDocument();
  expect(screen.getByText(/too slow, target under 1 s/)).toBeInTheDocument();
  expect(screen.getByText(/First hello after the call starts/)).toBeInTheDocument();
  expect(screen.getAllByText(/^OK$/).length).toBe(2);
  expect(screen.getByText(/lower the silence wait/i)).toBeInTheDocument();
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
