// Template list with a kind filter, plus create and edit dialogs and a confirm-before-delete step.
import { zodResolver } from "@hookform/resolvers/zod";
import DeleteOutline from "@mui/icons-material/DeleteOutline";
import Description from "@mui/icons-material/Description";
import EditOutlined from "@mui/icons-material/EditOutlined";
import { Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, MenuItem, Stack, TextField, Tooltip, Typography } from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { DataTable, type Column } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { StatusChip } from "../../components/StatusChip";
import { applyServerError, errorMessage } from "../../lib/apiError";
import { ConfirmDialog } from "../../lib/ConfirmDialog";
import { TextInput } from "../../lib/fields";
import type { Template, TemplateKind } from "../../types/api";
import {
  useCreateTemplateMutation, useDeleteTemplateMutation, useListTemplatesQuery, useUpdateTemplateMutation,
} from "./templatesApi";
import { TEMPLATE_FIELD_PATHS, templateSchema, type TemplateForm } from "./templateSchema";

const KINDS: TemplateKind[] = ["instructions", "tone"];

function TemplateDialog({ template, onClose }: { template?: Template; onClose: () => void }) {
  const [create] = useCreateTemplateMutation();
  const [update] = useUpdateTemplateMutation();
  const [error, setMessage] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm<TemplateForm>({
    resolver: zodResolver(templateSchema),
    defaultValues: { name: template?.name ?? "", kind: template?.kind ?? "instructions", body: template?.body ?? "", description: template?.description ?? "" },
  });
  const onSubmit = async (body: TemplateForm) => {
    setMessage(null);
    const res = template ? await update({ id: template.id, body }) : await create(body);
    if (res.error) return setMessage(applyServerError(res.error, setError, (p) => TEMPLATE_FIELD_PATHS.has(p), "name"));
    onClose();
  };
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md" aria-labelledby="template-title">
      <form onSubmit={handleSubmit(onSubmit)} noValidate>
        <DialogTitle id="template-title">{template ? "Edit template" : "Create template"}</DialogTitle>
        <DialogContent>
          <Stack spacing={4} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            <TextInput control={control} name="name" label="Name" required />
            <TextInput control={control} name="kind" label="Kind" select required>
              {KINDS.map((k) => <MenuItem key={k} value={k}>{k}</MenuItem>)}
            </TextInput>
            <TextInput control={control} name="description" label="Description" />
            <TextInput control={control} name="body" label="Body" multiline minRows={6} required />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={formState.isSubmitting}>Save</Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}

/** Route element for the template list, with create, edit and delete dialogs. */
export default function TemplatesPage() {
  const templates = useListTemplatesQuery();
  const [remove, removal] = useDeleteTemplateMutation();
  const [kind, setKind] = useState<TemplateKind | "">("");
  const [editing, setEditing] = useState<Template | "new" | null>(null);
  const [deleting, setDeleting] = useState<Template | null>(null);
  // The list endpoint has no kind parameter, so the filter is applied here.
  const rows = (templates.data ?? []).filter((t) => !kind || t.kind === kind);
  const columns: Column<Template>[] = [
    { key: "name", header: "Name", sortValue: (t) => t.name.toLowerCase(), render: (t) => (
      <>
        <Typography variant="body1" component="span" sx={{ fontWeight: 550 }}>{t.name}</Typography>
        <Typography variant="caption" color="text.secondary" display="block" noWrap sx={{ maxWidth: "60ch" }}>{t.description || t.body.split("\n")[0]}</Typography>
      </>
    ) },
    { key: "kind", header: "Kind", render: (t) => <StatusChip tone={t.kind === "instructions" ? "info" : "neutral"} label={t.kind} dot={false} /> },
    { key: "updated", header: "Updated", numeric: true, sortValue: (t) => t.updated_at, render: (t) => new Date(t.updated_at).toLocaleDateString() },
    { key: "actions", header: "", align: "right", width: 96, render: (t) => (
      <>
        <Tooltip title="Edit"><IconButton size="small" onClick={() => setEditing(t)} aria-label={`Edit ${t.name}`}><EditOutlined fontSize="small" /></IconButton></Tooltip>
        <Tooltip title="Delete"><IconButton size="small" color="error" onClick={() => setDeleting(t)} aria-label={`Delete ${t.name}`}><DeleteOutline fontSize="small" /></IconButton></Tooltip>
      </>
    ) },
  ];
  return (
    <Box>
      <PageHeader title="Templates" description="Reusable instruction and tone text that agents copy when they start from a template."
        actions={<Button variant="contained" onClick={() => setEditing("new")}>Create template</Button>} />
      <Stack spacing={4}>
        <TextField select label="Kind" value={kind} onChange={(e) => setKind(e.target.value as TemplateKind | "")} sx={{ minWidth: 160, alignSelf: "flex-start" }}>
          <MenuItem value="">All</MenuItem>
          {KINDS.map((k) => <MenuItem key={k} value={k}>{k}</MenuItem>)}
        </TextField>
        {templates.isError && <Alert severity="error">{errorMessage(templates.error)}</Alert>}
        {removal.isError && <Alert severity="error" onClose={() => removal.reset()}>{errorMessage(removal.error)}</Alert>}
        <DataTable label="Templates" columns={columns} rows={rows} getRowId={(t) => t.id} loading={templates.isLoading}
          empty={templates.data && (kind
            ? <Typography color="text.secondary" sx={{ textAlign: "center", py: 6 }}>No {kind} templates.</Typography>
            : <EmptyState icon={<Description />} title="No templates yet" body="Templates give new agents a starting instruction or tone."
                action={<Button variant="contained" onClick={() => setEditing("new")}>Create template</Button>} />)} />
      </Stack>
      {editing && <TemplateDialog template={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog
        open={!!deleting}
        title={`Delete ${deleting?.name ?? ""}?`}
        text="Agents that used this template keep their copied text; only the template is removed."
        onClose={() => setDeleting(null)}
        onConfirm={() => { if (deleting) void remove(deleting.id); setDeleting(null); }}
      />
    </Box>
  );
}
