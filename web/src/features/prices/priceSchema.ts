import { z } from "zod";
import { isDecimal, toPerUnit } from "../../lib/format";

export const PLAN_TIERS = ["pay_as_you_go", "pro", "growth", "business"] as const;
export const UNITS = ["token_in", "token_cached", "token_out", "stt_second", "tts_char"] as const;
const MAX_PER_UNIT = 1000; // mirrors InrPerUnit le=1000 in src/vap/schemas/price.py

/** Human-unit value as typed; must convert to a per-unit decimal within 0..1000. */
export const humanValue = z.string().trim().refine(isDecimal, "Enter a non-negative number");
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Pick a date");
const optionalDay = z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/, "Pick a date");

export const priceSchema = z
  .object({
    model_id: z.string().trim().min(1, "Model is required").max(100),
    unit: z.enum(UNITS),
    plan_tier: z.enum(PLAN_TIERS),
    value: humanValue,
    effective_from: day,
    effective_to: optionalDay,
    source_note: z.string(),
  })
  .superRefine((v, ctx) => {
    if (isDecimal(v.value) && Number(toPerUnit(v.value, v.unit)) > MAX_PER_UNIT)
      ctx.addIssue({ code: "custom", path: ["value"], message: "Per-unit price must be at most 1000" });
    if (v.effective_to && v.effective_to < v.effective_from)
      ctx.addIssue({ code: "custom", path: ["effective_to"], message: "Must be on or after the start date" });
  });
export type PriceForm = z.infer<typeof priceSchema>;
export const PRICE_FIELD_PATHS = new Set(["model_id", "unit", "plan_tier", "inr_per_unit", "effective_from", "effective_to", "source_note"]);
