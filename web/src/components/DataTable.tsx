// Generic data table: column definitions, optional client-side sorting, a loading skeleton, an empty state and row selection.
import { Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TableSortLabel } from "@mui/material";
import { useState, type ReactNode } from "react";
import { TableSkeleton } from "./Skeletons";

/** One column: `render` draws the cell, and `sortValue` makes the header sortable. */
export type Column<T> = {
  key: string; header: string; render: (row: T) => ReactNode;
  align?: "left" | "right"; numeric?: boolean; sortValue?: (row: T) => string | number; width?: number | string;
};

/** Table over `rows`. Sorting runs in the browser and applies only to columns that define `sortValue`. */
export function DataTable<T>({ columns, rows, getRowId, onRowClick, loading, empty, stickyHeader, dense, selectedId, label, skeletonRows = 5 }: {
  columns: Column<T>[]; rows: T[]; getRowId: (row: T) => string; onRowClick?: (row: T) => void; loading?: boolean;
  empty?: ReactNode; stickyHeader?: boolean; dense?: boolean; selectedId?: string; label: string; skeletonRows?: number;
}) {
  const [sort, setSort] = useState<{ key: string; dir: "asc" | "desc" } | null>(null);
  const col = columns.find((c) => c.key === sort?.key);
  const sorted = col?.sortValue && sort
    ? [...rows].sort((a, b) => {
        const [x, y] = [col.sortValue!(a), col.sortValue!(b)];
        return (x < y ? -1 : x > y ? 1 : 0) * (sort.dir === "asc" ? 1 : -1);
      })
    : rows;
  const toggle = (key: string) => setSort((s) => (s?.key === key && s.dir === "asc" ? { key, dir: "desc" } : { key, dir: "asc" }));
  const showEmpty = !loading && rows.length === 0 && empty;
  return (
    <TableContainer sx={{ maxHeight: stickyHeader ? 420 : undefined }}>
      <Table aria-label={label} stickyHeader={stickyHeader} size={dense ? "small" : "medium"}>
        <TableHead>
          <TableRow>
            {/* aria-sort on each sortable header lets screen readers announce the current order. */}
            {columns.map((c) => {
              const align = c.align ?? (c.numeric ? "right" : "left");
              const active = sort?.key === c.key;
              return (
                <TableCell key={c.key} scope="col" align={align} sx={{ width: c.width }} aria-sort={c.sortValue ? (active ? (sort.dir === "asc" ? "ascending" : "descending") : "none") : undefined}>
                  {c.sortValue ? <TableSortLabel active={active} direction={active ? sort.dir : "asc"} onClick={() => toggle(c.key)}>{c.header}</TableSortLabel> : c.header}
                </TableCell>
              );
            })}
          </TableRow>
        </TableHead>
        <TableBody>
          {loading && <TableSkeleton rows={skeletonRows} columns={columns.length} />}
          {!loading && sorted.map((row) => {
            const id = getRowId(row);
            return (
              <TableRow key={id} hover={!!onRowClick} selected={id === selectedId} onClick={onRowClick && (() => onRowClick(row))} sx={{ ...(onRowClick && { cursor: "pointer" }), ...(id === selectedId && { boxShadow: "inset 2px 0 0 var(--mui-palette-primary-main)" }) }}>
                {columns.map((c) => (
                  <TableCell key={c.key} align={c.align ?? (c.numeric ? "right" : "left")} className={c.numeric ? "num" : undefined} data-numeric={c.numeric ? "" : undefined}>{c.render(row)}</TableCell>
                ))}
              </TableRow>
            );
          })}
          {showEmpty && <TableRow><TableCell colSpan={columns.length} sx={{ borderBottom: 0 }}>{empty}</TableCell></TableRow>}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
