import { Button, Snackbar, TableCell, TableRow, TextField } from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { formatInr, perUnitIssue, toHuman, toPerUnit } from "../../lib/format";
import type { Price, PriceUpdate } from "../../types/api";
import { useUpdatePriceMutation } from "./pricesApi";

export function PriceRow({ price }: { price: Price }) {
  const [update, state] = useUpdatePriceMutation();
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const [value, setValue] = useState("");
  const [to, setTo] = useState("");
  const [note, setNote] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);
  const shownHuman = toHuman(price.inr_per_unit, price.unit);

  const start = () => {
    state.reset(); setValue(shownHuman); setTo(price.effective_to ?? ""); setNote(price.source_note); setLocalError(null); setEditing(true);
  };
  const cancel = () => { state.reset(); setLocalError(null); setEditing(false); };
  const save = async () => {
    const issue = perUnitIssue(value, price.unit);
    if (issue) return setLocalError(issue);
    if (to && to < price.effective_from) return setLocalError("Effective to must be on or after the start date");
    setLocalError(null);
    const body: PriceUpdate = { effective_to: to || null, source_note: note };
    // An untouched value is not re-sent, so display rounding can never rewrite the stored price.
    if (value.trim() !== shownHuman) body.inr_per_unit = toPerUnit(value, price.unit);
    const res = await update({ id: price.id, body });
    if (!res.error) { setEditing(false); setSaved(true); }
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
        ) : formatInr(shownHuman)}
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
            <Button size="small" onClick={cancel}>Cancel</Button>
          </>
        ) : <Button size="small" onClick={start} aria-label={`Edit ${label}`}>Edit</Button>}
        <Snackbar open={saved} autoHideDuration={4000} onClose={(_, reason) => reason !== "clickaway" && setSaved(false)} message={`Saved ${label}`} />
      </TableCell>
    </TableRow>
  );
}
