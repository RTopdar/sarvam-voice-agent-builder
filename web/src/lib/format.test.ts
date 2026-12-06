import { expect, it } from "vitest";
import { perMillion } from "./format";

it("perMillion scales decimal strings", () => {
  expect(perMillion("0.00012600")).toBe("₹126");
  expect(perMillion("0.00000025")).toBe("₹0.25");
  expect(perMillion("0")).toBe("₹0");
  expect(perMillion(undefined)).toBe("-");
});
it("perMillion never shows a nonzero price as zero", () => {
  expect(perMillion("0.000000001")).toBe("<₹0.01");
});
