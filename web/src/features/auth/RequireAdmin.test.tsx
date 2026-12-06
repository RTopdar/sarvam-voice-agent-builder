import { render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, expect, it } from "vitest";
import { makeStore } from "../../app/store";
import { RequireAdmin } from "./RequireAdmin";
import { tokensReceived, userLoaded, type User } from "./authSlice";

const user = (admin: boolean): User => ({
  id: "1", email: "a@b.co", full_name: null, is_active: true,
  is_superuser: admin, preferred_language: null, created_at: "2026-01-01T00:00:00Z",
});

function renderAt(login?: User) {
  const store = makeStore();
  if (login) {
    store.dispatch(tokensReceived({ access_token: "a", refresh_token: "r", token_type: "bearer" }));
    store.dispatch(userLoaded(login));
  }
  const router = createMemoryRouter(
    [
      { path: "/login", element: <p>login page</p> },
      { element: <RequireAdmin />, children: [{ path: "/apps", element: <p>secret</p> }] },
    ],
    { initialEntries: ["/apps"] },
  );
  render(<Provider store={store}><RouterProvider router={router} /></Provider>);
}

beforeEach(() => localStorage.clear());

it("RequireAdmin redirects anonymous to /login", () => {
  renderAt();
  expect(screen.getByText("login page")).toBeInTheDocument();
});

it("RequireAdmin shows 'Admin access required' for non-admin", () => {
  renderAt(user(false));
  expect(screen.getByText("Admin access required")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /log out/i })).toBeInTheDocument();
  expect(screen.getByText(/python -m vap\.cli create-admin --email <your email>/)).toBeInTheDocument();
});

it("RequireAdmin renders outlet for admin", () => {
  renderAt(user(true));
  expect(screen.getByText("secret")).toBeInTheDocument();
});
