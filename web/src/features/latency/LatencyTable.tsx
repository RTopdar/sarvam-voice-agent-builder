// Latency stats table, one row per model, stage and source. Rows over budget are flagged in the stage cell.
import ErrorOutline from "@mui/icons-material/ErrorOutline";
import { Table, TableBody, TableCell, TableContainer, TableHead, TableRow } from "@mui/material";
import { StatusChip } from "../../components/StatusChip";
import { formatMs } from "../../lib/format";
import type { LatencyStats } from "../../types/api";

/** Stats table for the given rows. `label` names the table for screen readers. */
export function LatencyTable({ rows, label = "Latency" }: { rows: LatencyStats[]; label?: string }) {
  return (
    <TableContainer>
      <Table size="small" aria-label={label} stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell>Model</TableCell><TableCell>Stage</TableCell><TableCell>Source</TableCell><TableCell align="right" className="num">n</TableCell>
            <TableCell align="right" className="num">OK rate</TableCell>
            <TableCell align="right" className="num">TTFT p50</TableCell><TableCell align="right" className="num">TTFT p90</TableCell><TableCell align="right" className="num">TTFT p95</TableCell>
            <TableCell align="right" className="num">Total p50</TableCell><TableCell align="right" className="num">Total p90</TableCell><TableCell align="right" className="num">Total p95</TableCell>
            <TableCell align="right" className="num">Tokens/s</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={`${r.model_id}|${r.stage}|${r.source}`} data-over-budget={r.over_budget}>
              <TableCell>{r.model_id}</TableCell>
              <TableCell>{r.stage}{r.over_budget && <> <StatusChip tone="error" label="Later replies over budget" icon={<ErrorOutline />} /></>}</TableCell>
              <TableCell>{r.source}</TableCell>
              <TableCell align="right" className="num">{r.n}</TableCell>
              <TableCell align="right" className="num">{Math.round(r.ok_rate * 100)}%</TableCell>
              <TableCell align="right" className="num">{formatMs(r.ttft_p50)}</TableCell><TableCell align="right" className="num">{formatMs(r.ttft_p90)}</TableCell><TableCell align="right" className="num">{formatMs(r.ttft_p95)}</TableCell>
              <TableCell align="right" className="num">{formatMs(r.total_p50)}</TableCell><TableCell align="right" className="num">{formatMs(r.total_p90)}</TableCell><TableCell align="right" className="num">{formatMs(r.total_p95)}</TableCell>
              <TableCell align="right" className="num">{r.tokens_per_s_p50 === null ? "-" : r.tokens_per_s_p50.toFixed(1)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
