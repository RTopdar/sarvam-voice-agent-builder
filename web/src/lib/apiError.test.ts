import { describe, expect, it } from "vitest";
import { UNREACHABLE, errorMessage, errorStatus } from "./apiError";

describe("errorMessage", () => {
  it("prefers the envelope message and appends the request id", () => {
    const e = { status: 409, data: { error: { message: "Taken", request_id: "r1" }, detail: "Taken" } };
    expect(errorMessage(e)).toBe("Taken (ref r1)");
  });
  it("shows the friendly message for network failures", () => {
    expect(errorMessage({ status: "FETCH_ERROR", error: "x" })).toBe(UNREACHABLE);
  });
  it("shows the friendly message with ref for 5xx", () => {
    const e = { status: 503, data: { error: { message: "busy", request_id: "r2" } } };
    expect(errorMessage(e)).toBe(`${UNREACHABLE} (ref r2)`);
  });
  it("shows a specific 503 message instead of the generic one", () => {
    const e = { status: 503, data: { error: { code: "service_unavailable", message: "Tokenizer unavailable" }, detail: "Tokenizer unavailable" } };
    expect(errorMessage(e)).toBe("Tokenizer unavailable");
  });
  it("falls back to detail string, then first 422 item, then fallback", () => {
    expect(errorMessage({ status: 400, data: { detail: "bad" } })).toBe("bad");
    expect(errorMessage({ status: 422, data: { detail: [{ msg: "required" }] } })).toBe("required");
    expect(errorMessage({ status: 400 }, "oops")).toBe("oops");
  });
});

describe("errorStatus", () => {
  it("returns numeric status only", () => {
    expect(errorStatus({ status: 409 })).toBe(409);
    expect(errorStatus({ status: "FETCH_ERROR" })).toBeUndefined();
  });
});
