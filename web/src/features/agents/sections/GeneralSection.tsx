import { Stack } from "@mui/material";
import type { Control } from "react-hook-form";
import { TextInput } from "../../../lib/fields";
import type { AgentForm } from "../agentSchema";

export function GeneralSection({ control, isNew }: { control: Control<AgentForm>; isNew: boolean }) {
  return (
    <Stack spacing={2} component="section" aria-label="General">
      <TextInput control={control} name="name" label="Name" required />
      <TextInput control={control} name="slug" label="Slug" required disabled={!isNew}
        helperText={isNew ? "Lowercase letters, digits, hyphens. Cannot be changed later." : "Cannot be changed"} />
      <TextInput control={control} name="description" label="Description" multiline minRows={2} />
    </Stack>
  );
}
