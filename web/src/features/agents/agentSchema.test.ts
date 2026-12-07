import { expect, it } from "vitest";
import { agentSchema, emptyAgent, toCreate, toUpdate } from "./agentSchema";

const form = {
  ...emptyAgent, name: "N", slug: "n-1", instructions: "text",
  voice: { model: "bulbul:v4-flash" as const, speaker: "simran_en_customer", pace: 1.2, pitch: null, loudness: null },
  model_params: { temperature: 0.5, top_p: null, max_tokens: null, reasoning_effort: null },
};

it("toUpdate drops nulls, keeps full voice, replaces model_params, omits slug", () => {
  const u = toUpdate(form, false);
  expect(u).not.toHaveProperty("slug");
  expect(u.voice).toEqual({ model: "bulbul:v4-flash", speaker: "simran_en_customer", pace: 1.2 });
  expect(u.model_params).toEqual({ temperature: 0.5 });
  expect(JSON.stringify(u)).not.toContain("null");
});

it("toUpdate strips reasoning_effort when the model has no reasoning", () => {
  const f = { ...form, model_params: { ...form.model_params, reasoning_effort: "low" } };
  expect(toUpdate(f, true).model_params).toEqual({ temperature: 0.5, reasoning_effort: "low" });
  expect(toUpdate(f, false).model_params).toEqual({ temperature: 0.5 });
});

it("toCreate sends empty text plus template id only when text equals the template body", () => {
  const body = (id: string) => (id === "t1" ? "Hello" : undefined);
  const same = toCreate({ ...form, instructions: "Hello", instructions_template_id: "t1" }, true, body);
  expect(same).toMatchObject({ instructions: "", instructions_template_id: "t1" });
  const edited = toCreate({ ...form, instructions: "Hello!", instructions_template_id: "t1" }, true, body);
  expect(edited).toMatchObject({ instructions: "Hello!", instructions_template_id: null });
});

it("accepts any non-empty catalog speaker; the server validates it", () => {
  for (const speaker of ["ashwin_en_sports_energetic", "simran_enhi_banking_expressive"]) {
    expect(agentSchema.safeParse({ ...form, voice: { ...form.voice, speaker } }).success).toBe(true);
  }
  expect(agentSchema.safeParse({ ...form, voice: { ...form.voice, speaker: "" } }).success).toBe(false);
});
