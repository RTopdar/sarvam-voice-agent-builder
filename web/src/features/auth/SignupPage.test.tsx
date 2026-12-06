import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { makeStore } from "../../app/store";
import { LoginPage } from "./LoginPage";
import { SignupPage } from "./SignupPage";

const resp = (status: number, b: unknown = {}) =>
  new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });
const user = { id: "1", email: "a@b.co", full_name: null, is_active: true, is_superuser: false, preferred_language: null, created_at: "x" };

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

function mount(fetchImpl: (r: Request) => Promise<Response> | Response = () => resp(500)) {
  const log: string[] = [];
  vi.stubGlobal("fetch", async (r: Request) => {
    log.push(`${r.method} ${new URL(r.url).pathname} ${await r.clone().text()}`);
    return fetchImpl(r);
  });
  const router = createMemoryRouter(
    [
      { path: "/signup", element: <SignupPage /> },
      { path: "/login", element: <LoginPage /> },
      { path: "/apps", element: <p>apps home</p> },
    ],
    { initialEntries: ["/signup"] },
  );
  render(<Provider store={makeStore()}><RouterProvider router={router} /></Provider>);
  return { log, router };
}

async function fill(email: string, pw: string, confirm: string) {
  await userEvent.type(screen.getByLabelText("Email"), email);
  await userEvent.type(screen.getByLabelText("Password"), pw);
  await userEvent.type(screen.getByLabelText("Confirm password"), confirm);
  await userEvent.click(screen.getByRole("button", { name: /create account/i }));
}

it("signup form blocks submit on short password and mismatch", async () => {
  const { log } = mount();
  await fill("a@b.co", "short", "other");
  expect(await screen.findByText("Password must be at least 8 characters")).toBeInTheDocument();
  expect(screen.getByText("Passwords do not match")).toBeInTheDocument();
  expect(log).toHaveLength(0);
});

it("successful signup registers, logs in form-encoded, then goes to /apps", async () => {
  const { log } = mount((r) => {
    if (r.url.endsWith("/auth/register")) return resp(201, user);
    if (r.url.endsWith("/auth/login")) return resp(200, { access_token: "a", refresh_token: "r", token_type: "bearer" });
    return resp(200, user);
  });
  await fill("a@b.co", "password1", "password1");
  await screen.findByText("apps home");
  expect(log[0]).toBe('POST /api/v1/auth/register {"email":"a@b.co","password":"password1"}');
  expect(log[1]).toMatch(/^POST \/api\/v1\/auth\/login username=a%40b\.co&password=password1$/);
});

it("409 shows the email field error", async () => {
  mount(() => resp(409, { detail: "Email already registered" }));
  await fill("a@b.co", "password1", "password1");
  expect(await screen.findByText("Email already registered")).toBeInTheDocument();
});

it("signup links to sign in and login links to sign up", async () => {
  const { router } = mount();
  await userEvent.click(screen.getByRole("link", { name: /sign in/i }));
  expect(router.state.location.pathname).toBe("/login");
  expect(screen.getByRole("link", { name: /create an account/i })).toHaveAttribute("href", "/signup");
});
