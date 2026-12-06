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

import { toHuman, toPerUnit } from "./format";
it("human <-> per-unit round trip is exact", () => {
  expect(toPerUnit("0.25", "token_in")).toBe("0.00000025");
  expect(toHuman("0.00000025", "token_in")).toBe("0.25");
  expect(toPerUnit("126", "token_out")).toBe("0.000126");
  expect(toPerUnit("1.5", "tts_char")).toBe("0.0015");
  expect(toHuman("0.01", "stt_second")).toBe("0.6");
});
it("accepts exponent notation from the API", () => {
  expect(toHuman("2.5E-7", "token_in")).toBe("0.25");
  expect(toHuman("1e-8", "token_in")).toBe("0.01");
  expect(toHuman("1.2E+2", "tts_char")).toBe("120000");
});
