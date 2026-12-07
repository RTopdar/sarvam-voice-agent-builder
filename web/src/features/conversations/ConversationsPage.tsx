// Paged list of calls, newest first, with an app filter and the latency health summary above the table.
import Forum from "@mui/icons-material/Forum";
import { Alert, Button, MenuItem, Stack, TextField } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router";
import { DataTable, type Column } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { errorMessage } from "../../lib/apiError";
import { useListAppsQuery } from "../apps/appsApi";
import { HealthSummary } from "../latency/HealthSummary";
import { useListConversationsQuery, type ConversationSummary } from "./conversationsApi";
import { inr, seconds } from "../../lib/format";

const PAGE = 20;
const cols: Column<ConversationSummary>[] = [
  { key: "app", header: "App", render: (c) => c.app_name },
  { key: "user", header: "Caller", render: (c) => c.user_id.slice(0, 8) },
  { key: "started", header: "Started", render: (c) => new Date(c.started_at).toLocaleString(), sortValue: (c) => c.started_at },
  { key: "duration", header: "Duration", numeric: true, render: (c) => seconds(c.duration_ms) },
  { key: "turns", header: "Turns", numeric: true, render: (c) => c.turns },
  { key: "interrupted", header: "Interruptions", numeric: true, render: (c) => c.interrupted_turns },
  { key: "handoffs", header: "Handoffs", numeric: true, render: (c) => c.handoff_count },
  { key: "cost", header: "Cost", numeric: true, render: (c) => inr(c.price_known ? c.cost_inr : null) },
];

/** Route element for the call list. Pages hold 20 calls, and paging is by offset. */
export default function ConversationsPage() {
  const [appId, setAppId] = useState("");
  const [offset, setOffset] = useState(0);
  const navigate = useNavigate();
  const apps = useListAppsQuery();
  const { data, isLoading, isError, error } = useListConversationsQuery({ app_id: appId, limit: PAGE, offset });
  return (
    <>
      <PageHeader title="Conversations" description="Every call, newest first. Open one to see what was said, how fast the agent replied and what it cost." />
      <Stack spacing={6}>
        <HealthSummary days={7} />
        <TextField select label="App" value={appId} onChange={(e) => { setAppId(e.target.value); setOffset(0); }} sx={{ maxWidth: 260 }}>
          <MenuItem value="">All apps</MenuItem>
          {(apps.data ?? []).map((a) => <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>)}
        </TextField>
        {isError && <Alert severity="error">{errorMessage(error)}. Reload the page, or check that the server is running.</Alert>}
        <DataTable label="Conversations" columns={cols} rows={data ?? []} getRowId={(c) => c.id} loading={isLoading}
          onRowClick={(c) => void navigate(`/conversations/${c.id}`)}
          empty={<EmptyState compact icon={<Forum />} title="No conversations yet" body="Press Talk to an agent and have a short chat; it shows up here."
            action={<Button component={RouterLink} to="/talk" variant="contained">Talk to an agent</Button>} />} />
        <Stack direction="row" spacing={2}>
          <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button>
          <Button disabled={(data?.length ?? 0) < PAGE} onClick={() => setOffset(offset + PAGE)}>Next</Button>
        </Stack>
      </Stack>
    </>
  );
}
