// Sticky footer shown while a form has unsaved edits. Its Save button is type="submit", so it submits the enclosing form.
import { Button, Paper, Typography } from "@mui/material";

/** Sticky unsaved-changes bar. It renders nothing unless `dirty` is true. */
export function SaveBar({ dirty, saving, onDiscard }: { dirty: boolean; saving: boolean; onDiscard: () => void }) {
  if (!dirty) return null;
  return (
    <Paper component="div" role="region" aria-label="Unsaved changes" square variant="outlined"
      sx={{ position: "sticky", bottom: 0, zIndex: 2, minHeight: 56, mt: 6, px: 4, display: "flex", alignItems: "center", gap: 2, borderWidth: "1px 0 0" }}>
      <Typography variant="body2" sx={{ flexGrow: 1 }}>Unsaved changes</Typography>
      <Button onClick={onDiscard} disabled={saving}>Discard</Button>
      <Button type="submit" variant="contained" disabled={saving}>Save</Button>
    </Paper>
  );
}
