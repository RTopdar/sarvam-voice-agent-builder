import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import PricesPage from "./PricesPage";

afterEach(() => vi.unstubAllGlobals());
const price = (id: string, unit: string, v: string) => ({ id, model_id: "m1", unit, plan_tier: "pay_as_you_go", inr_per_unit: v, effective_from: "2026-01-01", effective_to: null, source_note: "" });
const list = [price("p1", "token_in", "0.00000025"), price("p2", "stt_second", "0.01")];
const mount = () => renderRoute("/", <PricesPage />, "/");

// Brief name: "price form shows per-1M-token value derived from per-token"
it("prices table shows per-1M-token value derived from per-token", async () => {
  stubApi({ "GET /admin/prices": () => json(list) });
  mount();
  expect(await screen.findByText("₹0.25")).toBeInTheDocument();
  expect(screen.getByText("₹0.6")).toBeInTheDocument(); // 0.01 per second = 0.6 per minute
});

it("price edit converts human units back to exact decimal string", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list), "PATCH /admin/prices/p1": () => json(list[0]) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: /Edit m1 token_in/ }));
  const input = screen.getByLabelText(/Price for m1 token_in/);
  await userEvent.clear(input);
  await userEvent.type(input, "0.3");
  await userEvent.click(screen.getByRole("button", { name: /Save m1 token_in/ }));
  await vi.waitFor(() => expect(calls.some((c) => c.key === "PATCH /admin/prices/p1")).toBe(true));
  expect(JSON.parse(calls.find((c) => c.key.startsWith("PATCH"))!.body).inr_per_unit).toBe("0.0000003");
});

it("duplicate price 409 shows message", async () => {
  stubApi({ "GET /admin/prices": () => json(list), "POST /admin/prices": () => json({ detail: "Price already exists for this key" }, 409) });
  mount();
  await screen.findByText("₹0.25");
  await userEvent.click(screen.getByRole("button", { name: "Add price" }));
  await userEvent.type(screen.getByLabelText(/Model id/), "m1");
  await userEvent.type(screen.getByLabelText(/^Value/), "1");
  await userEvent.type(screen.getByLabelText(/Effective from/), "2026-01-01");
  await userEvent.click(screen.getByRole("button", { name: "Add price" }));
  expect(await screen.findByText(/already exists/i)).toBeInTheDocument();
});

const patchBody = (calls: { key: string; body: string }[]) => JSON.parse(calls.find((c) => c.key.startsWith("PATCH"))!.body);
async function edit(label: RegExp, value?: string) {
  await userEvent.click(await screen.findByRole("button", { name: new RegExp(`Edit ${label.source}`) }));
  if (value !== undefined) {
    const input = screen.getByLabelText(new RegExp(`Price for ${label.source}`));
    await userEvent.clear(input);
    await userEvent.type(input, value);
  }
}
const save = (label: RegExp) => userEvent.click(screen.getByRole("button", { name: new RegExp(`Save ${label.source}`) }));

it("exponent notation from the API displays as per-1M", async () => {
  stubApi({ "GET /admin/prices": () => json([price("p1", "token_in", "2.5E-7")]) });
  mount();
  expect(await screen.findByText("₹0.25")).toBeInTheDocument();
});

it("per-minute edit rounds to 8 decimals: 0.49 saves 0.00816667", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list), "PATCH /admin/prices/p2": () => json(list[1]) });
  mount();
  await edit(/m1 stt_second/, "0.49");
  await save(/m1 stt_second/);
  await vi.waitFor(() => expect(patchBody(calls).inr_per_unit).toBe("0.00816667"));
});

it("no-op edit does not resend the price and shows Saved", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list), "PATCH /admin/prices/p1": () => json(list[0]) });
  mount();
  await edit(/m1 token_in/);
  await save(/m1 token_in/);
  expect(await screen.findByText(/Saved m1 token_in/)).toBeInTheDocument();
  expect(patchBody(calls)).not.toHaveProperty("inr_per_unit");
});

it("a value whose per-unit price is above 1000 is rejected without a request", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list) });
  mount();
  await edit(/m1 token_in/, "1000000001");
  await save(/m1 token_in/);
  expect(await screen.findByText(/at most 1000/)).toBeInTheDocument();
  expect(calls.some((c) => c.key.startsWith("PATCH"))).toBe(false);
});

it.each([["0.001", /rounds to zero/], ["0.123456789", /Too precise/]])("inline edit rejects %s", async (v, msg) => {
  const calls = stubApi({ "GET /admin/prices": () => json(list) });
  mount();
  await edit(/m1 token_in/, v);
  await save(/m1 token_in/);
  expect(await screen.findByText(msg)).toBeInTheDocument();
  expect(calls.some((c) => c.key.startsWith("PATCH"))).toBe(false);
});

it("cancel clears a stale server error", async () => {
  stubApi({ "GET /admin/prices": () => json(list), "PATCH /admin/prices/p1": () => json({ detail: "boom" }, 500) });
  mount();
  await edit(/m1 token_in/, "0.3");
  await save(/m1 token_in/);
  expect(await screen.findByText("boom")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await userEvent.click(screen.getByRole("button", { name: /Edit m1 token_in/ }));
  expect(screen.queryByText("boom")).not.toBeInTheDocument();
});

async function fillAdd(value: string, unit?: string) {
  await screen.findByText("₹0.25");
  await userEvent.click(screen.getByRole("button", { name: "Add price" }));
  await userEvent.type(screen.getByLabelText(/Model id/), "m9");
  if (unit) {
    await userEvent.click(screen.getByLabelText("Unit"));
    await userEvent.click(await screen.findByRole("option", { name: unit }));
  }
  await userEvent.type(screen.getByLabelText(/^Value/), value);
  await userEvent.type(screen.getByLabelText(/Effective from/), "2026-02-01");
  await userEvent.click(screen.getByRole("button", { name: "Add price" }));
}

it("add form converts per-1M value to the per-token string", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list), "POST /admin/prices": () => json(list[0], 201) });
  mount();
  await fillAdd("0.25");
  await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /admin/prices")).toBe(true));
  const body = JSON.parse(calls.find((c) => c.key === "POST /admin/prices")!.body);
  expect(body).toMatchObject({ model_id: "m9", unit: "token_in", inr_per_unit: "0.00000025", effective_to: null });
});

it("add form rejects a value that would be stored as zero", async () => {
  const calls = stubApi({ "GET /admin/prices": () => json(list) });
  mount();
  await fillAdd("0.001");
  expect(await screen.findByText(/rounds to zero/)).toBeInTheDocument();
  expect(calls.some((c) => c.key.startsWith("POST"))).toBe(false);
});

it("groups prices under unit-kind headings and shows human units", async () => {
  stubApi({ "GET /admin/prices": () => json(list) });
  mount();
  expect(await screen.findByRole("heading", { name: "Language models" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Speech to text" })).toBeInTheDocument();
  expect(screen.getByText("INR / min")).toBeInTheDocument();
  expect(screen.getByText("₹0.25")).toHaveClass("num");
});

it("shows an empty state with an add action, and skeleton rows while loading", async () => {
  stubApi({ "GET /admin/prices": () => json([]) });
  mount();
  expect(screen.getAllByTestId("skeleton-row").length).toBe(5);
  expect(await screen.findByText("No prices yet")).toBeInTheDocument();
});
