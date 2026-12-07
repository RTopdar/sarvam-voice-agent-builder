// Price list grouped by kind of unit (language model, speech to text, text to speech), with model and tier filters and an add dialog.
import Payments from "@mui/icons-material/Payments";
import { Alert, Box, Button, Dialog, DialogContent, DialogTitle, MenuItem, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography } from "@mui/material";
import { Fragment, useState } from "react";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { TableSkeleton } from "../../components/Skeletons";
import { errorMessage } from "../../lib/apiError";
import { UNIT_INFO } from "../../lib/format";
import type { Price, PriceUnit } from "../../types/api";
import { AddPriceForm } from "./AddPriceForm";
import { PriceRow } from "./PriceRow";
import { useListPricesQuery } from "./pricesApi";
import { PLAN_TIERS } from "./priceSchema";

const GROUPS: { title: string; units: PriceUnit[] }[] = [
  { title: "Language models", units: ["token_in", "token_cached", "token_out"] },
  { title: "Speech to text", units: ["stt_second"] },
  { title: "Text to speech", units: ["tts_char"] },
];
const COLUMNS = ["Model", "Plan tier", "Price", "Unit", "Effective from", "Effective to", "Source note", ""];

/** Route element for the prices page: a grouped table with model and tier filters, and an add dialog. */
export default function PricesPage() {
  const prices = useListPricesQuery();
  const [model, setModel] = useState("");
  const [tier, setTier] = useState("");
  const [adding, setAdding] = useState(false);
  const all = prices.data ?? [];
  const shown = all.filter((p) => (!model || p.model_id === model) && (!tier || p.plan_tier === tier));
  const modelIds = [...new Set(all.map((p) => p.model_id))].sort();
  const byGroup = GROUPS.map((g) => ({ ...g, rows: shown.filter((p) => g.units.includes(p.unit)).sort((a: Price, b: Price) => a.model_id.localeCompare(b.model_id) || a.unit.localeCompare(b.unit)) })).filter((g) => g.rows.length);
  return (
    <Box>
      <PageHeader title="Prices" actions={<Button variant="contained" onClick={() => setAdding(true)}>Add price</Button>}
        description={`Stored per unit in INR; shown as ${UNIT_INFO.token_in.label}, ${UNIT_INFO.stt_second.label} and ${UNIT_INFO.tts_char.label}.`} />
      <Stack spacing={4}>
        <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: "wrap" }}>
          <TextField select label="Model" value={model} onChange={(e) => setModel(e.target.value)} sx={{ minWidth: 220 }}>
            <MenuItem value="">All</MenuItem>
            {modelIds.map((m) => <MenuItem key={m} value={m}>{m}</MenuItem>)}
          </TextField>
          <TextField select label="Plan tier" value={tier} onChange={(e) => setTier(e.target.value)} sx={{ minWidth: 160 }}>
            <MenuItem value="">All</MenuItem>
            {PLAN_TIERS.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
          </TextField>
        </Stack>
        {prices.isError && <Alert severity="error">{errorMessage(prices.error)}</Alert>}
        <TableContainer>
          <Table aria-label="Prices" stickyHeader>
            <TableHead>
              <TableRow>{COLUMNS.map((c, i) => <TableCell key={i} scope="col" align={c === "Price" ? "right" : "left"}>{c || <Box component="span" sx={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)" }}>Actions</Box>}</TableCell>)}</TableRow>
            </TableHead>
            <TableBody>
              {prices.isLoading && <TableSkeleton rows={5} columns={COLUMNS.length} />}
              {byGroup.map((g) => (
                <Fragment key={g.title}>
                  <TableRow>
                    <TableCell colSpan={COLUMNS.length} sx={{ bgcolor: "var(--vap-subtle)", py: 1, height: 32 }}>
                      <Typography variant="caption" color="text.secondary" component="h2" sx={{ fontWeight: 550 }}>{g.title}</Typography>
                    </TableCell>
                  </TableRow>
                  {g.rows.map((p) => <PriceRow key={p.id} price={p} />)}
                </Fragment>
              ))}
              {prices.data && byGroup.length === 0 && (
                <TableRow><TableCell colSpan={COLUMNS.length} sx={{ borderBottom: 0 }}>
                  {all.length === 0
                    ? <EmptyState icon={<Payments />} title="No prices yet" body="Prices drive every cost figure. Add the price of a model, speech or voice unit." action={<Button variant="contained" onClick={() => setAdding(true)}>Add price</Button>} />
                    : <Typography color="text.secondary" sx={{ textAlign: "center", py: 6 }}>No prices match these filters.</Typography>}
                </TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Stack>
      <Dialog open={adding} onClose={() => setAdding(false)} fullWidth maxWidth="sm" aria-labelledby="add-price-title">
        <DialogTitle id="add-price-title">Add price</DialogTitle>
        <DialogContent><Box sx={{ pt: 1 }}><AddPriceForm onDone={() => setAdding(false)} /></Box></DialogContent>
      </Dialog>
    </Box>
  );
}
