import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { makeStore } from "../../app/store";
import { LoginPage } from "./LoginPage";

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

const user = { id: "1", email: "a@b.co", full_name: null, is_active: true, is_superuser: true, preferred_language: null, created_at: "x" };
const ok = (b: unknown) => new Response(JSON.stringify(b), { status: 200, headers: { "Content-Type": "application/json" } });

async function submit(from: string | undefined, fetchImpl: (r: Request) => Promise<Response> | Response) {
  vi.stubGlobal("fetch", async (r: Request) => fetchImpl(r));
  const router = createMemoryRouter(
    [{ path: "/login", element: <LoginPage /> }, { path: "*", element: <p>landed</p> }, { path: "/apps", element: <p>apps home</p> }],
    { initialEntries: [{ pathname: "/login", state: from ? { from } : null }] },
  );
  render(<Provider store={makeStore()}><RouterProvider router={router} /></Provider>);
  await userEvent.type(screen.getByLabelText("Email"), "a@b.co");
  await userEvent.type(screen.getByLabelText("Password"), "pw");
  await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
  return router;
}
const happy = (r: Request) =>
  r.url.endsWith("/auth/login") ? ok({ access_token: "a", refresh_token: "r", token_type: "bearer" }) : ok(user);

it("login posts form-encoded username and password", async () => {
  let body = "";
  await submit(undefined, async (r) => {
    if (r.url.endsWith("/auth/login")) body = await r.clone().text();
    return happy(r);
  });
  await screen.findByText("apps home");
  expect(Object.fromEntries(new URLSearchParams(body))).toEqual({ username: "a@b.co", password: "pw" });
});

it("login redirects back to a safe from path", async () => {
  const router = await submit("/templates", happy);
  await vi.waitFor(() => expect(router.state.location.pathname).toBe("/templates"));
});

it("login ignores an unsafe from path", async () => {
  const router = await submit("//evil.example", happy);
  await vi.waitFor(() => expect(router.state.location.pathname).toBe("/apps"));
});

it("login shows the first message of a 422 detail array", async () => {
  await submit(undefined, () =>
    new Response(JSON.stringify({ detail: [{ msg: "field required" }] }), { status: 422, headers: { "Content-Type": "application/json" } }));
  expect(await screen.findByText("field required")).toBeInTheDocument();
});


it("login form shows validation errors on empty submit", async () => {
  const router = createMemoryRouter([{ path: "/login", element: <LoginPage /> }], { initialEntries: ["/login"] });
  render(<Provider store={makeStore()}><RouterProvider router={router} /></Provider>);
  await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
  expect(await screen.findByText("Enter a valid email")).toBeInTheDocument();
  expect(screen.getByText("Password is required")).toBeInTheDocument();
});
