import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import { ModelPicker } from "./ModelPicker";

afterEach(() => vi.unstubAllGlobals());
const base = { context_length: 128000, supports_tools: true, access: "standard", beta: false, default_parameters: {}, warnings: [], stale: false };
const models = [
  { ...base, id: "m-known", display_name: "Known", reasoning: { can_disable: true, default_on: true, efforts: ["low"], default_effort: "low" },
    prices: { token_in: "0.00000025", token_cached: "0.0000001", token_out: "0.000002" }, price_known: true, warnings: ["reasoning is on by default"] },
  { ...base, id: "m-new", display_name: "Newbie", reasoning: null, prices: {}, price_known: false },
];
const stats = [{ model_id: "m-known", stage: "llm", source: "probe", n: 3, ok_rate: 1, ttft_p50: 310, ttft_p90: 400, ttft_p95: 420 }];
const mount = () => renderRoute("/", <ModelPicker value="m-known" onChange={() => undefined} />, "/");

it("model picker shows 'price unknown' and 'not measured'", async () => {
  stubApi({ "GET /admin/models": () => json(models), "GET /admin/latency": () => json(stats) });
  mount();
  expect(await screen.findByText("price unknown")).toBeInTheDocument();
  expect(await screen.findByText(/310 ms/)).toBeInTheDocument();
  expect(screen.getByText("not measured")).toBeInTheDocument();
});

it("price shown per 1M tokens from decimal strings", async () => {
  stubApi({ "GET /admin/models": () => json(models), "GET /admin/latency": () => json([]) });
  mount();
  expect(await screen.findByText("₹0.25")).toBeInTheDocument();
  expect(screen.getByText("₹0.1")).toBeInTheDocument();
  expect(screen.getByText("₹2")).toBeInTheDocument();
});

it("model picker shows banner on 502", async () => {
  stubApi({ "GET /admin/models": () => json({ detail: "Sarvam model list unavailable" }, 502), "GET /admin/latency": () => json([]) });
  mount();
  expect(await screen.findByText(/model list unavailable/i, {}, { timeout: 3000 })).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: /m-known/ })).toBeChecked();
});

it("probe 503 message shown", async () => {
  stubApi({
    "GET /admin/models": () => json(models), "GET /admin/latency": () => json([]),
    "POST /admin/latency/probe": () => json({ detail: "SARVAM_API_KEY not configured" }, 503),
  });
  mount();
  await userEvent.click((await screen.findAllByRole("button", { name: /run probe/i }))[0]!);
  expect(await screen.findByText("SARVAM_API_KEY not configured")).toBeInTheDocument();
});

it("no placeholder row while the model list is loading", async () => {
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  stubApi({ "GET /admin/models": async () => { await gate; return json(models); }, "GET /admin/latency": () => json([]) });
  mount();
  expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  expect(screen.queryByText("price unknown")).not.toBeInTheDocument();
  release();
  expect(await screen.findByRole("radio", { name: /m-known/ })).toBeChecked();
});

it("sorting by output price reorders rows and marks cheapest and fastest", async () => {
  const cheap = { ...models[0]!, id: "m-cheap", display_name: "Cheap", prices: { token_in: "0.0000001", token_cached: "0.0000001", token_out: "0.0000005" } };
  stubApi({ "GET /admin/models": () => json([models[0], cheap]), "GET /admin/latency": () => json(stats) });
  mount();
  await screen.findByText("Cheap");
  expect(screen.getByText("Cheapest")).toBeInTheDocument();
  expect(screen.getByText("Fastest")).toBeInTheDocument();
  const order = () => screen.getAllByRole("radio").map((r) => r.getAttribute("aria-label"));
  expect(order()).toEqual(["Select m-known", "Select m-cheap"]);
  await userEvent.click(screen.getByRole("button", { name: "Output" }));
  expect(order()).toEqual(["Select m-cheap", "Select m-known"]);
  expect(screen.getByRole("columnheader", { name: "Output" })).toHaveAttribute("aria-sort", "ascending");
});
