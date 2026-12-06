import { Accordion, AccordionDetails, AccordionSummary, Alert, MenuItem, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { UNIT_INFO } from "../../lib/format";
import type { Price } from "../../types/api";
import { AddPriceForm } from "./AddPriceForm";
import { PriceRow } from "./PriceRow";
import { useListPricesQuery } from "./pricesApi";
import { PLAN_TIERS } from "./priceSchema";

export default function PricesPage() {
  const prices = useListPricesQuery();
  const [model, setModel] = useState("");
  const [tier, setTier] = useState("");
  const all = prices.data ?? [];
  const groups = new Map<string, Price[]>();
  for (const p of all) if ((!model || p.model_id === model) && (!tier || p.plan_tier === tier)) groups.set(p.model_id, [...(groups.get(p.model_id) ?? []), p]);
  const modelIds = [...new Set(all.map((p) => p.model_id))].sort();
  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <Typography variant="h4" component="h1" sx={{ flexGrow: 1 }}>Prices</Typography>
        <TextField select size="small" label="Model" value={model} onChange={(e) => setModel(e.target.value)} sx={{ minWidth: 220 }}>
          <MenuItem value="">All</MenuItem>
          {modelIds.map((m) => <MenuItem key={m} value={m}>{m}</MenuItem>)}
        </TextField>
        <TextField select size="small" label="Plan tier" value={tier} onChange={(e) => setTier(e.target.value)} sx={{ minWidth: 160 }}>
          <MenuItem value="">All</MenuItem>
          {PLAN_TIERS.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
        </TextField>
      </Stack>
      <Typography variant="body2" color="text.secondary">
        Stored per unit in INR; shown as {UNIT_INFO.token_in.label}, {UNIT_INFO.stt_second.label} and {UNIT_INFO.tts_char.label}.
      </Typography>
      {prices.isError && <Alert severity="error">{errorMessage(prices.error)}</Alert>}
      {prices.data && groups.size === 0 && <Alert severity="info">No prices match.</Alert>}
      {[...groups].map(([id, rows]) => (
        <Accordion key={id} defaultExpanded disableGutters>
          <AccordionSummary><Typography>{id}</Typography></AccordionSummary>
          <AccordionDetails>
            <Table size="small" aria-label={`Prices for ${id}`}>
              <TableHead>
                <TableRow>
                  <TableCell>Plan tier</TableCell><TableCell>Unit</TableCell><TableCell>Price (human unit)</TableCell>
                  <TableCell>Effective from</TableCell><TableCell>Effective to</TableCell><TableCell>Source note</TableCell><TableCell />
                </TableRow>
              </TableHead>
              <TableBody>{rows.map((p) => <PriceRow key={p.id} price={p} />)}</TableBody>
            </Table>
          </AccordionDetails>
        </Accordion>
      ))}
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Typography variant="h6" component="h2" sx={{ mb: 1 }}>Add price</Typography>
        <AddPriceForm />
      </Paper>
    </Stack>
  );
}
