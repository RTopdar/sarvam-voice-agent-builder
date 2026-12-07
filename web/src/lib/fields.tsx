// react-hook-form adapters for MUI text fields: a text input and a number input whose empty value is stored as null.
import { TextField, type TextFieldProps } from "@mui/material";
import { useController, type Control, type FieldValues, type Path } from "react-hook-form";

type Props<T extends FieldValues> = Omit<TextFieldProps, "name" | "defaultValue"> & { control: Control<T>; name: Path<T> };

/** MUI TextField wired through a Controller, showing the field error (client or server). */
export function TextInput<T extends FieldValues>({ control, name, ...rest }: Props<T>) {
  const { field, fieldState } = useController({ control, name });
  const { ref, ...bound } = field;
  return <TextField {...rest} {...bound} inputRef={ref} value={field.value ?? ""} error={!!fieldState.error} helperText={fieldState.error?.message ?? rest.helperText} />;
}

/** Optional number: empty input is null. */
export function NumberInput<T extends FieldValues>({ control, name, ...rest }: Props<T>) {
  const { field, fieldState } = useController({ control, name });
  return (
    <TextField
      {...rest}
      type="number"
      name={field.name}
      inputRef={field.ref}
      onBlur={field.onBlur}
      value={field.value ?? ""}
      onChange={(e) => field.onChange(e.target.value === "" ? null : Number(e.target.value))}
      error={!!fieldState.error}
      helperText={fieldState.error?.message ?? rest.helperText}
    />
  );
}
