import { Chip, Paper, Table, TableBody, TableCell, TableHead, TableRow } from "@mui/material";
import type { LatencyStats } from "../../types/api";

const ms = (v: number | null) => (v === null ? "-" : `${v} ms`);

export function LatencyTable({ rows, label = "Latency" }: { rows: LatencyStats[]; label?: string }) {
  return (
    <Paper variant="outlined" sx={{ overflowX: "auto" }}>
      <Table size="small" aria-label={label}>
        <TableHead>
          <TableRow>
            <TableCell>Model</TableCell><TableCell>Stage</TableCell><TableCell>Source</TableCell><TableCell align="right">n</TableCell>
            <TableCell align="right">OK rate</TableCell>
            <TableCell align="right">TTFT p50</TableCell><TableCell align="right">TTFT p90</TableCell><TableCell align="right">TTFT p95</TableCell>
            <TableCell align="right">Total p50</TableCell><TableCell align="right">Total p90</TableCell><TableCell align="right">Total p95</TableCell>
            <TableCell align="right">Tokens/s</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={`${r.model_id}|${r.stage}|${r.source}`} data-over-budget={r.over_budget} sx={r.over_budget ? { bgcolor: "error.light" } : undefined}>
              <TableCell>{r.model_id}</TableCell>
              <TableCell>{r.stage}{r.over_budget && <Chip size="small" color="error" label="over budget" sx={{ ml: 1 }} />}</TableCell>
              <TableCell>{r.source}</TableCell>
              <TableCell align="right">{r.n}</TableCell>
              <TableCell align="right">{Math.round(r.ok_rate * 100)}%</TableCell>
              <TableCell align="right">{ms(r.ttft_p50)}</TableCell><TableCell align="right">{ms(r.ttft_p90)}</TableCell><TableCell align="right">{ms(r.ttft_p95)}</TableCell>
              <TableCell align="right">{ms(r.total_p50)}</TableCell><TableCell align="right">{ms(r.total_p90)}</TableCell><TableCell align="right">{ms(r.total_p95)}</TableCell>
              <TableCell align="right">{r.tokens_per_s_p50 === null ? "-" : r.tokens_per_s_p50.toFixed(1)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Paper>
  );
}
