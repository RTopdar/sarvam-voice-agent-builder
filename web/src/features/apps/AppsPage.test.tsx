import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { json, renderRoute, stubApi } from "../../test/utils";
import AppsPage from "./AppsPage";

afterEach(() => vi.unstubAllGlobals());
const app = { id: "a1", name: "Bank", slug: "bank", general_instruction: "", default_language: "en-IN", orchestrator_agent_id: null, history_window: 20, is_active: true, created_at: "x", updated_at: "t", agent_count: 2, ready: true };
const mount = (at = "/apps") => renderRoute("/apps", <AppsPage />, at);

it("shows skeleton rows while loading", () => {
  stubApi({ "GET /admin/apps": () => new Promise<Response>(() => undefined) });
  mount();
  expect(screen.getAllByTestId("skeleton-row")).toHaveLength(5);
  expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
});

it("first-use empty state offers next actions", async () => {
  stubApi({ "GET /admin/apps": () => json([]) });
  mount();
  expect(await screen.findByText("No apps yet")).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: "Create app" })).toHaveLength(2);
  expect(screen.getByRole("link", { name: "Browse templates" })).toBeInTheDocument();
});

it("lists apps with status text and tabular agent count, and opens the dialog via ?new=1", async () => {
  stubApi({ "GET /admin/apps": () => json([app]) });
  mount("/apps?new=1");
  expect(await screen.findByText("Bank")).toBeInTheDocument();
  expect(screen.getByText("Ready")).toBeInTheDocument();
  expect(screen.getByText("2")).toHaveClass("num");
  expect(screen.getByRole("dialog", { name: "Create app" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).toBeNull();
});
