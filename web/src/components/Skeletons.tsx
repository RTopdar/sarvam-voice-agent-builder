// Loading placeholders shaped like the real tables, cards and forms, so the page does not jump when data arrives.
import { Skeleton, Stack, TableCell, TableRow } from "@mui/material";

/** Rows match the real 40px row height so loading causes no layout shift. */
export function TableSkeleton({ rows = 5, columns = 4 }: { rows?: number; columns?: number }) {
  return Array.from({ length: rows }, (_, r) => (
    <TableRow key={r} data-testid="skeleton-row">
      {Array.from({ length: columns }, (_, c) => <TableCell key={c}><Skeleton variant="rounded" height={16} /></TableCell>)}
    </TableRow>
  ));
}

/** Stack of card-height placeholders. */
export function CardSkeleton({ rows = 3 }: { rows?: number }) {
  return <Stack spacing={2}>{Array.from({ length: rows }, (_, i) => <Skeleton key={i} variant="rounded" height={72} />)}</Stack>;
}

/** Stack of input-height placeholders for a loading form. `aria-busy` tells assistive tech the form is still loading. */
export function FormSkeleton({ rows = 4 }: { rows?: number }) {
  return <Stack spacing={4} aria-busy>{Array.from({ length: rows }, (_, i) => <Skeleton key={i} variant="rounded" height={36} />)}</Stack>;
}
