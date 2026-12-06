import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import AppDetailPage from "./AppDetailPage";

afterEach(() => vi.unstubAllGlobals());
const app = { id: "a1", name: "Bank", slug: "bank", general_instruction: "", default_language: "en-IN", orchestrator_agent_id: null, history_window: 20, is_active: true, created_at: "x", updated_at: "t1", agent_count: 0, ready: false };

it("saved message survives the refetch after save", async () => {
  let current = app;
  const calls = stubApi({
    "GET /admin/apps/a1": () => json(current),
    "GET /admin/apps/a1/agents": () => json([]),
    "PATCH /admin/apps/a1": () => { current = { ...app, name: "Bank 2", updated_at: "t2" }; return json(current); },
  });
  renderRoute("/apps/:appId", <AppDetailPage />, "/apps/a1");
  await userEvent.type(await screen.findByLabelText(/^Name/), "2");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await screen.findByText("Saved");
  await waitFor(() => expect(calls.filter((c) => c.key === "GET /admin/apps/a1").length).toBeGreaterThan(1));
  await new Promise((r) => setTimeout(r, 200));
  expect(screen.getByText("Saved")).toBeInTheDocument();
});
