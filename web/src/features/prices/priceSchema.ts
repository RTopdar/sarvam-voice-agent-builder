// Validation for the add-price form: the unit and plan-tier lists, plus the value and date rules.
import { z } from "zod";
import { isDecimal, perUnitIssue } from "../../lib/format";

/** Plan tiers a price can belong to, in the order the form lists them. */
export const PLAN_TIERS = ["pay_as_you_go", "pro", "growth", "business"] as const;
/** Price units the form accepts. */
export const UNITS = ["token_in", "token_cached", "token_out", "stt_second", "tts_char"] as const;

/** Human-unit value as typed; must convert to a per-unit decimal within 0..1000. */
export const humanValue = z.string().trim().refine(isDecimal, "Enter a non-negative number");
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Pick a date");
const optionalDay = z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/, "Pick a date");

/** Add-price rules. The value must convert to a per-unit price that can be stored exactly, and the end date cannot precede the start. */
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
    const issue = isDecimal(v.value) ? perUnitIssue(v.value, v.unit) : null;
    if (issue) ctx.addIssue({ code: "custom", path: ["value"], message: issue });
    if (v.effective_to && v.effective_to < v.effective_from)
      ctx.addIssue({ code: "custom", path: ["effective_to"], message: "Must be on or after the start date" });
  });
export type PriceForm = z.infer<typeof priceSchema>;
/** Field names the server can report errors on. AddPriceForm maps `inr_per_unit` back to the `value` input. */
export const PRICE_FIELD_PATHS = new Set(["model_id", "unit", "plan_tier", "inr_per_unit", "effective_from", "effective_to", "source_note"]);
