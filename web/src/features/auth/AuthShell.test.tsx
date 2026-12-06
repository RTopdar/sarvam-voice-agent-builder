import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { AuthShell } from "./AuthShell";

it("renders one h1 and a decorative aria-hidden brand panel", () => {
  render(<AuthShell title="Sign in"><button>Go</button></AuthShell>);
  expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  const panel = screen.getByTestId("brand-panel");
  expect(panel).toHaveAttribute("aria-hidden", "true");
  expect(panel.querySelector("svg")).toHaveAttribute("role", "presentation");
  expect(screen.queryByRole("heading", { name: /voice agents your team/i })).toBeNull();
});
