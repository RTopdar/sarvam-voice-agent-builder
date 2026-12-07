// Prompt section of the agent form: instructions and tone fields, each with a menu that copies in a saved template.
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

/** Instructions and tone fields. `apply` receives the picked template, so the parent can record its id. */
export function PromptSection({ control, apply }: Props) {
  return (
    <Stack spacing={3}>
      <TemplateMenu kind="instructions" label="instructions" onPick={(id, b) => apply("instructions", id, b)} />
      <TextInput control={control} name="instructions" label="Instructions" multiline minRows={8} />
      <TemplateMenu kind="tone" label="tone" onPick={(id, b) => apply("tone", id, b)} />
      <TextInput control={control} name="tone" label="Tone" multiline minRows={3} />
    </Stack>
  );
}
