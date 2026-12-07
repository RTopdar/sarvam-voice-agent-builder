// Validation for the template form. The field limits are the same as the backend schema.
import { z } from "zod";

// Limits mirror src/vap/schemas/template.py
export const templateSchema = z.object({
  name: z.string().trim().min(1, "Name is required").max(100, "Max 100 characters"),
  kind: z.enum(["instructions", "tone"]),
  body: z.string().trim().min(1, "Body is required").max(20_000, "Max 20000 characters"),
  description: z.string(),
});
export type TemplateForm = z.infer<typeof templateSchema>;
/** Field names the server can report errors on, used to route 422 responses onto the form. */
export const TEMPLATE_FIELD_PATHS = new Set(["name", "kind", "body", "description"]);
