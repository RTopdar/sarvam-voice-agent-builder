// Validation for app create and edit forms. The field names match what the server reports errors on.
import { z } from "zod";
import { LANGUAGE_CODES } from "../../lib/languages";
import { SLUG_MESSAGE, SLUG_RE } from "../agents/agentSchema";

const lang = z.enum(LANGUAGE_CODES as [string, ...string[]]);
const name = z.string().trim().min(1, "Name is required").max(100, "Max 100 characters");
const instruction = z.string().max(10_000, "Max 10000 characters");
const window = z.number("Enter a number").int("Whole number").min(2, "Min 2").max(100, "Max 100");

/** Create-app rules. The slug is set only at creation, so the edit schema leaves it out. */
export const appCreateSchema = z.object({
  name, slug: z.string().regex(SLUG_RE, SLUG_MESSAGE), general_instruction: instruction, default_language: lang, history_window: window,
});
/** Edit-app rules: the create rules without the slug, which cannot change. */
export const appEditSchema = appCreateSchema.omit({ slug: true });
export type AppCreateForm = z.infer<typeof appCreateSchema>;
export type AppEditForm = z.infer<typeof appEditSchema>;
/** Field names the server can report errors on, used to route 409 and 422 responses onto inputs. */
export const APP_FIELD_PATHS = new Set(["name", "slug", "general_instruction", "default_language", "history_window"]);
