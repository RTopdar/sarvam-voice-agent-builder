// Model section of the agent form: the model picker and sampling parameters. The reasoning-effort field appears only for models that report reasoning.
import { MenuItem, Stack, TextField } from "@mui/material";
import { Controller, useWatch, type Control } from "react-hook-form";
import { NumberInput } from "../../../lib/fields";
import { ModelPicker } from "../../models/ModelPicker";
import { useListModelsQuery } from "../../models/modelsApi";
import type { AgentForm } from "../agentSchema";

/** Model picker and sampling parameters. `setModel` is supplied by the parent, which also resets dependent fields. */
export function ModelSection({ control, setModel }: { control: Control<AgentForm>; setModel: (id: string) => void }) {
  const modelName = useWatch({ control, name: "model_name" });
  const reasoning = useListModelsQuery().data?.find((m) => m.id === modelName)?.reasoning;
  return (
    <Stack spacing={4}>
      <ModelPicker value={modelName} onChange={setModel} />
      {reasoning && (
        <Controller control={control} name="model_params.reasoning_effort" render={({ field }) => (
          <TextField select label="Reasoning effort" value={field.value ?? ""} onChange={(e) => field.onChange(e.target.value || null)}>
            <MenuItem value="">Model default</MenuItem>
            {reasoning.efforts.map((e) => <MenuItem key={e} value={e}>{e}</MenuItem>)}
          </TextField>
        )} />
      )}
      <NumberInput control={control} name="model_params.temperature" label="Temperature" helperText="0 - 2" slotProps={{ htmlInput: { min: 0, max: 2, step: 0.1 } }} />
      <NumberInput control={control} name="model_params.top_p" label="Top p" helperText="0 - 1" slotProps={{ htmlInput: { min: 0, max: 1, step: 0.05 } }} />
      <NumberInput control={control} name="model_params.max_tokens" label="Max tokens" helperText="1 - 131072" slotProps={{ htmlInput: { min: 1, max: 131072 } }} />
    </Stack>
  );
}
