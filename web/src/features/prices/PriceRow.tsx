import { Button, TableCell, TableRow, TextField } from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { formatInr, isDecimal, toHuman, toPerUnit } from "../../lib/format";
import type { Price } from "../../types/api";
import { useUpdatePriceMutation } from "./pricesApi";

const MAX_PER_UNIT = 1000;

export function PriceRow({ price }: { price: Price }) {
  const [update, state] = useUpdatePriceMutation();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const [to, setTo] = useState("");
  const [note, setNote] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const start = () => {
    setValue(toHuman(price.inr_per_unit, price.unit)); setTo(price.effective_to ?? ""); setNote(price.source_note); setLocalError(null); setEditing(true);
  };
  const save = async () => {
    if (!isDecimal(value) || Number(toPerUnit(value, price.unit)) > MAX_PER_UNIT) return setLocalError("Enter a non-negative price within range");
    if (to && to < price.effective_from) return setLocalError("Effective to must be on or after the start date");
    setLocalError(null);
    const res = await update({ id: price.id, body: { inr_per_unit: toPerUnit(value, price.unit), effective_to: to || null, source_note: note } });
    if (!res.error) setEditing(false);
  };
  const err = localError ?? (state.isError ? errorMessage(state.error) : null);
  const label = `${price.model_id} ${price.unit} ${price.plan_tier}`;

  return (
    <TableRow hover>
      <TableCell>{price.plan_tier}</TableCell>
      <TableCell>{price.unit}</TableCell>
      <TableCell>
        {editing ? (
          <TextField size="small" label="Price" value={value} onChange={(e) => setValue(e.target.value)} error={!!err} helperText={err} slotProps={{ htmlInput: { "aria-label": `Price for ${label}` } }} />
        ) : formatInr(toHuman(price.inr_per_unit, price.unit))}
      </TableCell>
      <TableCell>{price.effective_from}</TableCell>
      <TableCell>
        {editing ? <TextField size="small" type="date" value={to} onChange={(e) => setTo(e.target.value)} slotProps={{ htmlInput: { "aria-label": `Effective to for ${label}` } }} /> : (price.effective_to ?? "open")}
      </TableCell>
      <TableCell>
        {editing ? <TextField size="small" value={note} onChange={(e) => setNote(e.target.value)} slotProps={{ htmlInput: { "aria-label": `Source note for ${label}` } }} /> : price.source_note}
      </TableCell>
      <TableCell align="right">
        {editing ? (
          <>
            <Button size="small" onClick={() => void save()} disabled={state.isLoading} aria-label={`Save ${label}`}>Save</Button>
            <Button size="small" onClick={() => setEditing(false)}>Cancel</Button>
          </>
        ) : <Button size="small" onClick={start} aria-label={`Edit ${label}`}>Edit</Button>}
      </TableCell>
    </TableRow>
  );
}
