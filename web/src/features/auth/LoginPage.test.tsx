import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, expect, it } from "vitest";
import { makeStore } from "../../app/store";
import { LoginPage } from "./LoginPage";

beforeEach(() => localStorage.clear());

it("login form shows validation errors on empty submit", async () => {
  const router = createMemoryRouter([{ path: "/login", element: <LoginPage /> }], { initialEntries: ["/login"] });
  render(<Provider store={makeStore()}><RouterProvider router={router} /></Provider>);
  await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
  expect(await screen.findByText("Enter a valid email")).toBeInTheDocument();
  expect(screen.getByText("Password is required")).toBeInTheDocument();
});
