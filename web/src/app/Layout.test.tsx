import { ThemeProvider } from "@mui/material";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeStore } from "./store";
import { tokensReceived } from "../features/auth/authSlice";
import { Layout } from "./Layout";
import { SIDEBAR_KEY } from "./Sidebar";
import { theme } from "./theme";

function mount(at = "/latency") {
  const store = makeStore();
  const router = createMemoryRouter(
    [{ element: <Layout />, children: [{ path: "*", element: <h1>Page body</h1> }] }],
    { initialEntries: [at] },
  );
  render(<Provider store={store}><ThemeProvider theme={theme} defaultMode="system"><RouterProvider router={router} /></ThemeProvider></Provider>);
  return { store, router };
}

const dark = (matches: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({
  matches: matches && q.includes("dark"), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
}));

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute("data-mui-color-scheme");
  vi.unstubAllGlobals();
});

describe("Layout shell", () => {
  it("marks the active route and offers breadcrumbs, landmarks, skip link first", async () => {
    mount("/latency");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Latency" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Apps" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveStyle({ maxWidth: "1200px" });
    await userEvent.tab();
    expect(screen.getByText("Skip to content")).toHaveFocus();
  });

  it("collapse persists to localStorage", async () => {
    mount();
    await userEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(localStorage.getItem(SIDEBAR_KEY)).toBe("collapsed");
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toHaveAttribute("aria-expanded", "false");
  });

  it("starts collapsed when persisted", () => {
    localStorage.setItem(SIDEBAR_KEY, "collapsed");
    mount();
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();
  });

  it("theme toggle changes the scheme and persists the mode", async () => {
    dark(false);
    mount();
    await waitFor(() => expect(document.documentElement).toHaveAttribute("data-mui-color-scheme", "light"));
    await userEvent.click(await screen.findByRole("button", { name: "Switch to light theme" }));
    await userEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    await waitFor(() => expect(document.documentElement).toHaveAttribute("data-mui-color-scheme", "dark"));
    expect(localStorage.getItem("mui-mode")).toBe("dark");
  });

  it("respects prefers-color-scheme in system mode", async () => {
    dark(true);
    mount();
    await waitFor(() => expect(document.documentElement).toHaveAttribute("data-mui-color-scheme", "dark"));
  });

  it("Log out dispatches logout", async () => {
    const { store } = mount();
    store.dispatch(tokensReceived({ access_token: "a", refresh_token: "r", token_type: "bearer" }));
    vi.stubGlobal("fetch", async () => new Response(null, { status: 204 }));
    await userEvent.click(screen.getByRole("button", { name: "User menu" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Log out" }));
    expect(store.getState().auth.accessToken).toBeNull();
  });
});
