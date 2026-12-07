// Language and voice sections of the agent form: languages, voice model, speaker, and pace, pitch and loudness.
import { Autocomplete, Chip, MenuItem, Stack, TextField } from "@mui/material";
import { Controller, useWatch, type Control } from "react-hook-form";
import { LANGUAGES, LANGUAGE_CODES } from "../../../lib/languages";
import { NumberInput } from "../../../lib/fields";
import { useListVoicesQuery } from "../voicesApi";
import type { AgentForm } from "../agentSchema";

/** Language multi-select. Changing it can change which speakers are offered. */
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

const joinNames = (names: string[]) => (names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : (names[0] ?? ""));

function SpeakerField({ control }: { control: Control<AgentForm> }) {
  const [model, languages] = useWatch({ control, name: ["voice.model", "languages"] });
  const voices = useListVoicesQuery(model);
  const names = languages.map((c) => LANGUAGES[c] ?? c);
  const all = voices.data ?? [];
  // A voice fits if it supports at least one chosen language.
  const fits = all.filter((v) => v.languages.some((l) => languages.includes(l)));
  const label = (s: string) => all.find((v) => v.speaker === s)?.label ?? s;
  let help = `These are the speakers available for ${joinNames(names)}`;
  if (voices.isLoading) help = "Loading the available speakers...";
  else if (voices.isError) help = "Could not load the speaker list. Your current choice is kept.";
  else if (fits.length === 0) help = `No speakers found for ${joinNames(names)} with this voice model. Try another language or voice model.`;
  return (
    <Controller control={control} name="voice.speaker" render={({ field, fieldState }) => {
      const missing = field.value && !voices.isLoading && !voices.isError && !fits.some((v) => v.speaker === field.value);
      // Keeps a saved speaker selectable even when it no longer fits the current language and model.
      const current = field.value && !fits.some((v) => v.speaker === field.value) ? [field.value] : [];
      const options = [...fits.map((v) => v.speaker), ...current];
      return (
        <Stack spacing={1}>
          <Autocomplete options={options} value={field.value || null} loading={voices.isLoading} noOptionsText="No speakers to show"
            onChange={(_, v) => field.onChange(v ?? "")} getOptionLabel={label} blurOnSelect
            renderInput={(p) => <TextField {...p} label="Speaker" inputRef={field.ref} error={!!fieldState.error}
              helperText={fieldState.error?.message ?? help} />} />
          {missing && <Chip color="warning" size="small" sx={{ alignSelf: "flex-start" }} label="This voice is not available for the selected model or language" />}
        </Stack>
      );
    }} />
  );
}

/** Voice model, speaker and tuning fields. Pitch and loudness appear only for bulbul:v4-flash. */
export function VoiceSection({ control, onModelChange }: { control: Control<AgentForm>; onModelChange: (m: string) => void }) {
  const model = useWatch({ control, name: "voice.model" });
  const v4 = model === "bulbul:v4-flash";
  return (
    <Stack spacing={4}>
      <Controller control={control} name="voice.model" render={({ field, fieldState }) => (
        <TextField select label="Voice model" value={field.value} error={!!fieldState.error} helperText={fieldState.error?.message}
          onChange={(e) => { field.onChange(e.target.value); onModelChange(e.target.value); }}>
          <MenuItem value="bulbul:v4-flash">bulbul:v4-flash</MenuItem>
          <MenuItem value="bulbul:v3">bulbul:v3</MenuItem>
        </TextField>
      )} />
      <SpeakerField control={control} />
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
