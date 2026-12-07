// One row of the prices table with inline editing. An untouched value is not re-sent, so display rounding cannot change a stored price.
import Check from "@mui/icons-material/Check";
import Close from "@mui/icons-material/Close";
import EditOutlined from "@mui/icons-material/EditOutlined";
import { IconButton, Snackbar, TableCell, TableRow, TextField, Tooltip, Typography } from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { UNIT_INFO, formatInr, perUnitIssue, toHuman, toPerUnit } from "../../lib/format";
import type { Price, PriceUpdate } from "../../types/api";
import { useUpdatePriceMutation } from "./pricesApi";

/** One price row. Saving always sends the end date and source note, and sends the price only when it was edited. */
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
    <TableRow hover sx={{ "&:hover .row-actions, &:focus-within .row-actions": { opacity: 1 } }}>
      <TableCell>{price.model_id}</TableCell>
      <TableCell>{price.plan_tier}</TableCell>
      <TableCell align="right" className="num">
        {editing ? (
          <TextField size="small" label="Price" value={value} onChange={(e) => setValue(e.target.value)} error={!!err} helperText={err} slotProps={{ htmlInput: { "aria-label": `Price for ${label}` } }} />
        ) : formatInr(shownHuman)}
      </TableCell>
      <TableCell><Typography variant="caption" color="text.secondary">{UNIT_INFO[price.unit].label.replace("₹", "INR")}</Typography></TableCell>
      <TableCell className="num">{price.effective_from}</TableCell>
      <TableCell className="num">
        {editing ? <TextField size="small" type="date" value={to} onChange={(e) => setTo(e.target.value)} slotProps={{ htmlInput: { "aria-label": `Effective to for ${label}` } }} /> : (price.effective_to ?? "open")}
      </TableCell>
      <TableCell>
        {editing ? <TextField size="small" value={note} onChange={(e) => setNote(e.target.value)} slotProps={{ htmlInput: { "aria-label": `Source note for ${label}` } }} /> : price.source_note}
      </TableCell>
      <TableCell align="right" sx={{ whiteSpace: "nowrap" }}>
        {editing ? (
          <>
            <Tooltip title="Save"><span><IconButton size="small" onClick={() => void save()} disabled={state.isLoading} aria-label={`Save ${label}`}><Check fontSize="small" /></IconButton></span></Tooltip>
            <Tooltip title="Cancel"><IconButton size="small" onClick={cancel} aria-label="Cancel"><Close fontSize="small" /></IconButton></Tooltip>
          </>
        ) : (
          <Tooltip title="Edit">
            <IconButton className="row-actions" size="small" onClick={start} aria-label={`Edit ${label}`}
              sx={{ opacity: 0, transition: "opacity 150ms", "@media (hover: none)": { opacity: 1 }, "&:focus-visible": { opacity: 1 } }}><EditOutlined fontSize="small" /></IconButton>
          </Tooltip>
        )}
        <Snackbar open={saved} autoHideDuration={4000} onClose={(_, reason) => reason !== "clickaway" && setSaved(false)} message={`Saved ${label}`} />
      </TableCell>
    </TableRow>
  );
}
