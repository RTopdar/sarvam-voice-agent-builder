import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import TemplatesPage from "./TemplatesPage";

afterEach(() => vi.unstubAllGlobals());
const t = (id: string, name: string, kind: string) => ({ id, name, kind, body: "b", description: "", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" });
const list = [t("1", "Polite", "tone"), t("2", "Support rules", "instructions")];
const mount = () => renderRoute("/", <TemplatesPage />, "/");

it("template form rejects empty body", async () => {
  const calls = stubApi({ "GET /admin/templates": () => json(list) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Create template" }));
  await userEvent.type(screen.getByLabelText(/^Name/), "X");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("Body is required")).toBeInTheDocument();
  expect(calls.some((c) => c.key === "POST /admin/templates")).toBe(false);
});

it("template delete asks for confirmation", async () => {
  const calls = stubApi({ "GET /admin/templates": () => json(list), "DELETE /admin/templates/1": () => new Response(null, { status: 204 }) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Delete Polite" }));
  expect(screen.getByText(/keep their copied text/)).toBeInTheDocument();
  expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(false);
  await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
  await vi.waitFor(() => expect(calls.some((c) => c.key === "DELETE /admin/templates/1")).toBe(true));
});

it("kind filter shows only matching rows", async () => {
  stubApi({ "GET /admin/templates": () => json(list) });
  mount();
  await screen.findByText("Polite");
  await userEvent.click(screen.getByLabelText("Kind"));
  await userEvent.click(await screen.findByRole("option", { name: "tone" }));
  expect(screen.getByText("Polite")).toBeInTheDocument();
  expect(screen.queryByText("Support rules")).not.toBeInTheDocument();
});

it("empty list shows a first-use state with a create action; loading shows skeleton rows", async () => {
  stubApi({ "GET /admin/templates": () => json([]) });
  mount();
  expect(screen.getAllByTestId("skeleton-row").length).toBeGreaterThan(0);
  expect(await screen.findByText("No templates yet")).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: "Create template" })).toHaveLength(2);
});
