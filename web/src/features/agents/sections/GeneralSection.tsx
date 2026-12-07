// First section of the agent form: name, slug, description, and the orchestrator checkbox (new agents only).
import { Checkbox, FormControlLabel, Stack } from "@mui/material";
import { Controller, type Control } from "react-hook-form";
import { TextInput } from "../../../lib/fields";
import type { AgentForm } from "../agentSchema";

/** Name, slug, description and the orchestrator checkbox, which is shown only for new agents. */
export function GeneralSection({ control, isNew }: { control: Control<AgentForm>; isNew: boolean }) {
  return (
    <Stack spacing={4}>
      <TextInput control={control} name="name" label="Name" required />
      <TextInput control={control} name="slug" label="Slug" required disabled={!isNew}
        helperText={isNew ? "Lowercase letters, digits, hyphens. Cannot be changed later." : "Cannot be changed"} />
      <TextInput control={control} name="description" label="Description" multiline minRows={2} />
      {isNew && (
        <Controller control={control} name="is_orchestrator" render={({ field }) => (
          <FormControlLabel label="Make this the orchestrator" control={<Checkbox checked={field.value} onChange={(e) => field.onChange(e.target.checked)} />} />
        )} />
      )}
    </Stack>
  );
}
