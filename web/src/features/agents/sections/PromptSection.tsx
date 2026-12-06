import { Button, Menu, MenuItem, Stack } from "@mui/material";
import { useState } from "react";
import type { Control } from "react-hook-form";
import { TextInput } from "../../../lib/fields";
import type { TemplateKind } from "../../../types/api";
import { useListTemplatesQuery } from "../../templates/templatesApi";
import type { AgentForm } from "../agentSchema";

function TemplateMenu({ kind, label, onPick }: { kind: TemplateKind; label: string; onPick: (id: string, body: string) => void }) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const { data = [] } = useListTemplatesQuery();
  const options = data.filter((t) => t.kind === kind);
  return (
    <>
      <Button size="small" onClick={(e) => setAnchor(e.currentTarget)} aria-haspopup="menu">Start {label} from template</Button>
      <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
        {options.length === 0 && <MenuItem disabled>No {kind} templates</MenuItem>}
        {options.map((t) => (
          <MenuItem key={t.id} onClick={() => { onPick(t.id, t.body); setAnchor(null); }}>{t.name}</MenuItem>
        ))}
      </Menu>
    </>
  );
}

interface Props {
  control: Control<AgentForm>;
  apply: (kind: TemplateKind, id: string, body: string) => void;
}

export function PromptSection({ control, apply }: Props) {
  return (
    <Stack spacing={1} component="section" aria-label="Prompt">
      <TemplateMenu kind="instructions" label="instructions" onPick={(id, b) => apply("instructions", id, b)} />
      <TextInput control={control} name="instructions" label="Instructions" multiline minRows={6} />
      <TemplateMenu kind="tone" label="tone" onPick={(id, b) => apply("tone", id, b)} />
      <TextInput control={control} name="tone" label="Tone" multiline minRows={3} />
    </Stack>
  );
}
