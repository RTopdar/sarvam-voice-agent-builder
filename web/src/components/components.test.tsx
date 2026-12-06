import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DataTable } from "./DataTable";
import { EmptyState } from "./EmptyState";
import { LatencyPill } from "./LatencyPill";
import { PageHeader } from "./PageHeader";
import { StatCard } from "./StatCard";
import { StatusChip } from "./StatusChip";

describe("StatusChip", () => {
  it("always renders text plus a dot or icon", () => {
    render(<StatusChip tone="success" label="Ready" />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.getByTestId("status-dot")).toBeInTheDocument();
  });
  it("shows a custom icon instead of the dot", () => {
    render(<StatusChip tone="error" label="Over" icon={<svg data-testid="ic" />} />);
    expect(screen.getByTestId("ic")).toBeInTheDocument();
    expect(screen.queryByTestId("status-dot")).toBeNull();
  });
});

describe("LatencyPill", () => {
  it("dash for null, text for values", () => {
    const { rerender } = render(<LatencyPill ms={null} />);
    expect(screen.getByText("-")).toBeInTheDocument();
    rerender(<LatencyPill ms={1500} budgetMs={1000} />);
    expect(screen.getByText("1,500 ms")).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("renders title, body and action", () => {
    render(<EmptyState icon={<svg />} title="No apps yet" body="Explain why" action={<button>Create app</button>} />);
    expect(screen.getByText("No apps yet")).toBeInTheDocument();
    expect(screen.getByText("Explain why")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create app" })).toBeInTheDocument();
  });
});

describe("PageHeader", () => {
  it("has exactly one h1 and renders actions and description", () => {
    render(<PageHeader title="Apps" description="Desc" actions={<button>Go</button>} />);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Apps" })).toBeInTheDocument();
    expect(screen.getByText("Desc")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Go" })).toBeInTheDocument();
  });
});

describe("StatCard", () => {
  it("error tone shows over-budget text", () => {
    render(<StatCard label="p50" value="1,200" unit="ms" tone="error" data-over-budget="true" />);
    expect(screen.getByText("Over budget")).toBeInTheDocument();
  });
  it("loading shows no value", () => {
    render(<StatCard label="p50" value="9" loading />);
    expect(screen.queryByText("9")).toBeNull();
  });
});

type Row = { id: string; name: string; n: number };
const rows: Row[] = [{ id: "a", name: "b", n: 2 }, { id: "b", name: "a", n: 9 }];
const cols = [
  { key: "name", header: "Name", render: (r: Row) => r.name, sortValue: (r: Row) => r.name },
  { key: "n", header: "N", render: (r: Row) => r.n, numeric: true },
];

describe("DataTable", () => {
  it("sort toggles aria-sort and order", async () => {
    render(<DataTable label="t" columns={cols} rows={rows} getRowId={(r) => r.id} />);
    const th = screen.getByRole("columnheader", { name: "Name" });
    expect(th).toHaveAttribute("aria-sort", "none");
    await userEvent.click(within(th).getByRole("button"));
    expect(th).toHaveAttribute("aria-sort", "ascending");
    expect(screen.getAllByRole("row")[1]).toHaveTextContent("a");
    await userEvent.click(within(th).getByRole("button"));
    expect(th).toHaveAttribute("aria-sort", "descending");
  });
  it("numeric cells are tabular", () => {
    render(<DataTable label="t" columns={cols} rows={rows} getRowId={(r) => r.id} />);
    expect(screen.getByText("9")).toHaveClass("num");
  });
  it("loading renders skeleton rows, empty renders slot", () => {
    const { rerender } = render(<DataTable label="t" columns={cols} rows={[]} getRowId={(r) => r.id} loading skeletonRows={3} />);
    expect(screen.getAllByTestId("skeleton-row")).toHaveLength(3);
    rerender(<DataTable label="t" columns={cols} rows={[]} getRowId={(r) => r.id} empty={<p>Nothing</p>} />);
    expect(screen.getByText("Nothing")).toBeInTheDocument();
  });
  it("row click fires", async () => {
    let got = "";
    render(<DataTable label="t" columns={cols} rows={rows} getRowId={(r) => r.id} onRowClick={(r) => (got = r.id)} />);
    await userEvent.click(screen.getByText("9"));
    expect(got).toBe("b");
  });
});
