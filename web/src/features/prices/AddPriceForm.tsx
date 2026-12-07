import { zodResolver } from "@hookform/resolvers/zod";
// Form for adding one price row. Values are typed in human units and converted to the stored per-unit form before sending.
import { Alert, Button, MenuItem, Stack } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch, type FieldPath } from "react-hook-form";
import { applyServerError, errorStatus } from "../../lib/apiError";
import { TextInput } from "../../lib/fields";
import { UNIT_INFO, toPerUnit } from "../../lib/format";
import { useCreatePriceMutation } from "./pricesApi";
import { PLAN_TIERS, PRICE_FIELD_PATHS, UNITS, priceSchema, type PriceForm } from "./priceSchema";

/** Message for a 409: the same model, unit, tier and start date already has a price. */
export const DUPLICATE_PRICE = "A price for this model/unit/tier/start date already exists";
const defaults: PriceForm = { model_id: "", unit: "token_in", plan_tier: "pay_as_you_go", value: "", effective_from: "", effective_to: "", source_note: "" };

/** Add-price form. When `onDone` is given, a Close button calls it. */
export function AddPriceForm({ onDone }: { onDone?: () => void }) {
  const [create] = useCreatePriceMutation();
  const [error, setMessage] = useState<string | null>(null);
  const { control, handleSubmit, setError, reset, formState } = useForm<PriceForm>({ resolver: zodResolver(priceSchema), defaultValues: defaults });
  const unit = useWatch({ control, name: "unit" });
  const onSubmit = async (v: PriceForm) => {
    setMessage(null);
    const res = await create({
      model_id: v.model_id, unit: v.unit, plan_tier: v.plan_tier, inr_per_unit: toPerUnit(v.value, v.unit),
      effective_from: v.effective_from, effective_to: v.effective_to || null, source_note: v.source_note,
    });
    if (!res.error) { reset(defaults); return onDone?.(); }
    if (errorStatus(res.error) === 409) return setError("effective_from", { type: "server", message: DUPLICATE_PRICE });
    // Server field names differ from form names for the value field.
    setMessage(applyServerError(res.error, (n, e) => setError(((n as string) === "inr_per_unit" ? "value" : n) as FieldPath<PriceForm>, e), (p) => PRICE_FIELD_PATHS.has(p)));
  };
  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate aria-label="Add price">
      <Stack spacing={4}>
        {error && <Alert severity="error">{error}</Alert>}
        <Stack spacing={4}>
          <TextInput control={control} name="model_id" label="Model id" size="small" required />
          <TextInput control={control} name="unit" label="Unit" size="small" select sx={{ minWidth: 140 }}>
            {UNITS.map((u) => <MenuItem key={u} value={u}>{u}</MenuItem>)}
          </TextInput>
          <TextInput control={control} name="plan_tier" label="Plan tier" size="small" select sx={{ minWidth: 160 }}>
            {PLAN_TIERS.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
          </TextInput>
          <TextInput control={control} name="value" label="Value" size="small" required helperText={UNIT_INFO[unit].label} />
          <TextInput control={control} name="effective_from" label="Effective from" type="date" size="small" required slotProps={{ inputLabel: { shrink: true } }} />
          <TextInput control={control} name="effective_to" label="Effective to" type="date" size="small" slotProps={{ inputLabel: { shrink: true } }} />
          <TextInput control={control} name="source_note" label="Source note" size="small" />
          <Stack direction="row" spacing={2} sx={{ justifyContent: "flex-end" }}>
            {onDone && <Button onClick={onDone} type="button">Close</Button>}
            <Button type="submit" variant="contained" disabled={formState.isSubmitting}>Add price</Button>
          </Stack>
        </Stack>
      </Stack>
    </form>
  );
}
