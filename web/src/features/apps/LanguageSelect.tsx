import { MenuItem, TextField } from "@mui/material";
import { useController, type Control, type FieldValues, type Path } from "react-hook-form";
import { LANGUAGES } from "../../lib/languages";

export function LanguageSelect<T extends FieldValues>({ control, name }: { control: Control<T>; name: Path<T> }) {
  const { field } = useController({ control, name });
  return (
    <TextField select label="Default language" {...field}>
      {Object.entries(LANGUAGES).map(([code, label]) => <MenuItem key={code} value={code}>{label} ({code})</MenuItem>)}
    </TextField>
  );
}
