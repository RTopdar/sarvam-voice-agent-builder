import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import PricesPage from "./PricesPage";

afterEach(() => vi.unstubAllGlobals());
const price = (id: string, unit: string, v: string) => ({ id, model_id: "m1", unit, plan_tier: "pay_as_you_go", inr_per_unit: v, effective_from: "2026-01-01", effective_to: null, source_note: "" });
const list = [price("p1", "token_in", "0.00000025"), price("p2", "stt_second", "0.01")];
const mount = () => renderRoute("/", <PricesPage />, "/");

it("price form shows per-1M-token value derived from per-token", async () => {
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
  await userEvent.type(screen.getByLabelText(/Model id/), "m1");
  await userEvent.type(screen.getByLabelText(/^Value/), "1");
  await userEvent.type(screen.getByLabelText(/Effective from/), "2026-01-01");
  await userEvent.click(screen.getByRole("button", { name: "Add price" }));
  expect(await screen.findByText(/already exists/i)).toBeInTheDocument();
});
