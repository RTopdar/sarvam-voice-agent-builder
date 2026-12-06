import { zodResolver } from "@hookform/resolvers/zod";
import {
  Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Paper, Stack, Table, TableBody, TableCell,
  TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { useForm } from "react-hook-form";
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
          <Stack spacing={2} sx={{ pt: 1 }}>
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

export default function TemplatesPage() {
  const templates = useListTemplatesQuery();
  const [remove, removal] = useDeleteTemplateMutation();
  const [kind, setKind] = useState<TemplateKind | "">("");
  const [editing, setEditing] = useState<Template | "new" | null>(null);
  const [deleting, setDeleting] = useState<Template | null>(null);
  // The list endpoint has no kind parameter, so the filter is applied here.
  const rows = (templates.data ?? []).filter((t) => !kind || t.kind === kind);
  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <Typography variant="h4" component="h1" sx={{ flexGrow: 1 }}>Templates</Typography>
        <TextField select size="small" label="Kind" value={kind} onChange={(e) => setKind(e.target.value as TemplateKind | "")} sx={{ minWidth: 160 }}>
          <MenuItem value="">All</MenuItem>
          {KINDS.map((k) => <MenuItem key={k} value={k}>{k}</MenuItem>)}
        </TextField>
        <Button variant="contained" onClick={() => setEditing("new")}>Create template</Button>
      </Stack>
      {templates.isError && <Alert severity="error">{errorMessage(templates.error)}</Alert>}
      {removal.isError && <Alert severity="error" onClose={() => removal.reset()}>{errorMessage(removal.error)}</Alert>}
      <Paper variant="outlined">
        <Table aria-label="Templates">
          <TableHead>
            <TableRow><TableCell>Name</TableCell><TableCell>Kind</TableCell><TableCell>Description</TableCell><TableCell>Updated</TableCell><TableCell /></TableRow>
          </TableHead>
          <TableBody>
            {rows.map((t) => (
              <TableRow key={t.id} hover>
                <TableCell>{t.name}</TableCell>
                <TableCell>{t.kind}</TableCell>
                <TableCell>{t.description}</TableCell>
                <TableCell>{new Date(t.updated_at).toLocaleDateString()}</TableCell>
                <TableCell align="right">
                  <Button size="small" onClick={() => setEditing(t)} aria-label={`Edit ${t.name}`}>Edit</Button>
                  <Button size="small" color="error" onClick={() => setDeleting(t)} aria-label={`Delete ${t.name}`}>Delete</Button>
                </TableCell>
              </TableRow>
            ))}
            {templates.data && rows.length === 0 && <TableRow><TableCell colSpan={5}>No templates.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </Paper>
      {editing && <TemplateDialog template={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
      <ConfirmDialog
        open={!!deleting}
        title={`Delete ${deleting?.name ?? ""}?`}
        text="Agents that used this template keep their copied text; only the template is removed."
        onClose={() => setDeleting(null)}
        onConfirm={() => { if (deleting) void remove(deleting.id); setDeleting(null); }}
      />
    </Stack>
  );
}
