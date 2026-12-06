import { Autocomplete, Chip, MenuItem, Stack, TextField } from "@mui/material";
import { Controller, useWatch, type Control } from "react-hook-form";
import { LANGUAGES, LANGUAGE_CODES } from "../../../lib/languages";
import { NumberInput, TextInput } from "../../../lib/fields";
import type { AgentForm } from "../agentSchema";

export function LanguageSection({ control }: { control: Control<AgentForm> }) {
  return (
    <Controller control={control} name="languages" render={({ field, fieldState }) => (
      <Autocomplete multiple options={LANGUAGE_CODES} value={field.value} onChange={(_, v) => field.onChange(v)}
        getOptionLabel={(c) => `${LANGUAGES[c]} (${c})`} disableCloseOnSelect
        renderValue={(v, props) => v.map((c) => <Chip {...props({ index: v.indexOf(c) })} key={c} size="small" label={c} />)}
        renderInput={(p) => <TextField {...p} label="Languages" error={!!fieldState.error} helperText={fieldState.error?.message} />} />
    )} />
  );
}

export function VoiceSection({ control, onModelChange }: { control: Control<AgentForm>; onModelChange: (m: string) => void }) {
  const model = useWatch({ control, name: "voice.model" });
  const v4 = model === "bulbul:v4-flash";
  return (
    <Stack spacing={2} component="section" aria-label="Voice">
      <Controller control={control} name="voice.model" render={({ field, fieldState }) => (
        <TextField select label="Voice model" value={field.value} error={!!fieldState.error} helperText={fieldState.error?.message}
          onChange={(e) => { field.onChange(e.target.value); onModelChange(e.target.value); }}>
          <MenuItem value="bulbul:v4-flash">bulbul:v4-flash</MenuItem>
          <MenuItem value="bulbul:v3">bulbul:v3</MenuItem>
        </TextField>
      )} />
      <TextInput control={control} name="voice.speaker" label="Speaker"
        helperText={v4 ? "e.g. simran_en_customer" : "e.g. anushka (single lowercase word)"} />
      <NumberInput control={control} name="voice.pace" label="Pace" slotProps={{ htmlInput: { min: 0.5, max: 2, step: 0.1 } }} helperText="0.5 - 2.0" />
      {v4 && (
        <>
          <NumberInput control={control} name="voice.pitch" label="Pitch" slotProps={{ htmlInput: { min: -0.5, max: 0.5, step: 0.1 } }} helperText="-0.5 - 0.5 (v4 only)" />
          <NumberInput control={control} name="voice.loudness" label="Loudness" slotProps={{ htmlInput: { min: 0.1, max: 2.5, step: 0.1 } }} helperText="0.1 - 2.5 (v4 only)" />
        </>
      )}
    </Stack>
  );
}
