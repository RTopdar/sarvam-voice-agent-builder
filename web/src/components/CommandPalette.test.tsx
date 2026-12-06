import { ThemeProvider } from "@mui/material";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { Layout } from "../app/Layout";
import { makeStore } from "../app/store";
import { theme } from "../app/theme";
import { json, stubApi } from "../test/utils";

afterEach(() => vi.unstubAllGlobals());
const app = { id: "a1", name: "Support bot", slug: "support", agent_count: 1, ready: true, default_language: "en-IN" };

function mount(at = "/apps") {
  stubApi({ "GET /admin/apps": () => json([app]), "GET /admin/apps/a1/agents": () => json([]) });
  const router = createMemoryRouter([{ element: <Layout />, children: [{ path: "*", element: <h1>body</h1> }] }], { initialEntries: [at] });
  render(<Provider store={makeStore()}><ThemeProvider theme={theme}><RouterProvider router={router} /></ThemeProvider></Provider>);
  return router;
}

it("Ctrl+K opens the palette, filters, Enter navigates, focus returns", async () => {
  const router = mount();
  const trigger = screen.getByRole("button", { name: "Search or jump to" });
  trigger.focus();
  await userEvent.keyboard("{Control>}k{/Control}");
  const input = await screen.findByRole("combobox", { name: "Search commands" });
  expect(input).toHaveAttribute("aria-expanded", "true");
  await userEvent.type(input, "laten");
  expect(screen.getAllByRole("option")).toHaveLength(1);
  await userEvent.keyboard("{Enter}");
  expect(router.state.location.pathname).toBe("/latency");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(trigger).toHaveFocus();
});

it("Escape closes, arrows move the active option, and apps are searchable", async () => {
  const router = mount();
  await userEvent.click(screen.getByRole("button", { name: "Search or jump to" }));
  const input = await screen.findByRole("combobox");
  const first = screen.getAllByRole("option")[0]!;
  expect(input).toHaveAttribute("aria-activedescendant", first.id);
  await userEvent.keyboard("{ArrowDown}");
  expect(input).toHaveAttribute("aria-activedescendant", screen.getAllByRole("option")[1]!.id);
  await userEvent.type(input, "support");
  await userEvent.keyboard("{Enter}");
  expect(router.state.location.pathname).toBe("/apps/a1");
  await userEvent.keyboard("{Control>}k{/Control}");
  await screen.findByRole("combobox");
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

it("shows an empty message and the create commands", async () => {
  const router = mount();
  await userEvent.keyboard("{Meta>}k{/Meta}");
  const input = await screen.findByRole("combobox");
  await userEvent.type(input, "zzzz");
  expect(screen.getByText('No results for "zzzz"')).toBeInTheDocument();
  await userEvent.clear(input);
  await userEvent.type(input, "new app");
  await userEvent.keyboard("{Enter}");
  expect(router.state.location.pathname + router.state.location.search).toBe("/apps?new=1");
});

it("the dialog has an accessible name", async () => {
  mount();
  await userEvent.click(screen.getByRole("button", { name: "Search or jump to" }));
  expect(await screen.findByRole("dialog", { name: "Command palette" })).toBeInTheDocument();
});
