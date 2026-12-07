// Agent form schema, plus the conversions between form values and the create and update request bodies.
import { z } from "zod";
import { LANGUAGE_CODES } from "../../lib/languages";
import { DEFAULT_MODEL } from "../../lib/constants";
import type { Agent, AgentCreate, AgentUpdate, ModelOption, ModelParams } from "../../types/api";

/** Allowed slug: 2 to 40 lowercase letters, digits or hyphens. */
export const SLUG_RE = /^[a-z0-9-]{2,40}$/;
export const SLUG_MESSAGE = "Use 2-40 lowercase letters, digits and hyphens";
const num = (min: number, max: number) => z.number().min(min, `Min ${min}`).max(max, `Max ${max}`).nullable();

const voice = z
  .object({
    model: z.enum(["bulbul:v4-flash", "bulbul:v3"]),
    speaker: z.string().min(1, "Speaker is required"),
    pace: num(0.5, 2),
    pitch: num(-0.5, 0.5),
    loudness: num(0.1, 2.5),
  })
  .superRefine((v, ctx) => {
    const v4 = v.model === "bulbul:v4-flash";
    if (!v4 && v.pitch != null) ctx.addIssue({ code: "custom", path: ["pitch"], message: "Pitch is only supported on v4" });
    if (!v4 && v.loudness != null) ctx.addIssue({ code: "custom", path: ["loudness"], message: "Loudness is only supported on v4" });
  });

/** Client-side validation for the agent form. It runs before any request is sent. */
export const agentSchema = z.object({
  name: z.string().trim().min(1, "Name is required").max(100, "Max 100 characters"),
  slug: z.string().regex(SLUG_RE, SLUG_MESSAGE),
  description: z.string().max(500, "Max 500 characters"),
  instructions: z.string().max(20_000, "Max 20000 characters"),
  tone: z.string().max(2_000, "Max 2000 characters"),
  instructions_template_id: z.string().nullable(),
  tone_template_id: z.string().nullable(),
  is_orchestrator: z.boolean(),
  languages: z.array(z.enum(LANGUAGE_CODES as [string, ...string[]])).min(1, "Pick at least one language"),
  voice,
  model_name: z.string().min(1, "Pick a model").max(100),
  model_params: z.object({
    temperature: num(0, 2),
    top_p: num(0, 1),
    max_tokens: z.number().int("Whole number").min(1, "Min 1").max(131_072, "Max 131072").nullable(),
    reasoning_effort: z.string().max(20).nullable(),
  }),
});
export type AgentForm = z.infer<typeof agentSchema>;

/** Starting values for a new agent: English, the bulbul v4-flash voice model, and the default chat model. */
export const emptyAgent: AgentForm = {
  name: "", slug: "", description: "", instructions: "", tone: "", instructions_template_id: null, tone_template_id: null, is_orchestrator: false,
  languages: ["en-IN"],
  voice: { model: "bulbul:v4-flash", speaker: "simran_en_customer", pace: null, pitch: null, loudness: null },
  model_name: DEFAULT_MODEL, model_params: { temperature: null, top_p: null, max_tokens: null, reasoning_effort: null },
};

/** Converts a stored agent into form values. Missing optional numbers become null, so the inputs stay controlled. */
export const toForm = (a: Agent): AgentForm => ({
  ...emptyAgent, name: a.name, slug: a.slug, description: a.description, instructions: a.instructions, tone: a.tone,
  languages: a.languages, model_name: a.model_name,
  voice: { model: a.voice.model, speaker: a.voice.speaker, pace: a.voice.pace ?? null, pitch: a.voice.pitch ?? null, loudness: a.voice.loudness ?? null },
  model_params: {
    temperature: a.model_params.temperature ?? null, top_p: a.model_params.top_p ?? null,
    max_tokens: a.model_params.max_tokens ?? null, reasoning_effort: a.model_params.reasoning_effort ?? null,
  },
});

/** The backend rejects explicit nulls, so unset optionals are omitted. */
const dropNulls = <T extends object>(o: T) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null)) as T;

/** Effort to keep after picking `model`: cleared when the model lacks reasoning or does not offer it. Unlisted models keep it. */
export function effortFor(model: ModelOption | undefined, current: string | null): string | null {
  if (!model || current === null) return current;
  if (!model.reasoning) return null;
  const { efforts } = model.reasoning;
  return efforts.length > 0 && !efforts.includes(current) ? null : current;
}

/**
 * Builds the update body. `reasoning` false (the model is known to lack reasoning) drops the effort.
 * `withVoice` false (voice fields untouched) omits the voice, so a stored speaker Sarvam later dropped does not block other edits.
 */
export function toUpdate(f: AgentForm, reasoning: boolean, withVoice = true): AgentUpdate {
  const params = dropNulls(f.model_params) as ModelParams;
  if (!reasoning) delete params.reasoning_effort;
  return {
    name: f.name, description: f.description, instructions: f.instructions, tone: f.tone, languages: f.languages,
    model_name: f.model_name, model_params: params,
    ...(withVoice && { voice: dropNulls(f.voice) as AgentUpdate["voice"] }),
  };
}

/**
 * The backend records source_template_id only when the text is empty at create and it copies the body itself,
 * so unedited template text is sent as "" plus the id; edited text is sent as is with no id.
 */
export function toCreate(f: AgentForm, reasoning: boolean, bodyOf: (templateId: string) => string | undefined): AgentCreate {
  const pick = (text: string, id: string | null) => {
    const unedited = id !== null && text !== "" && text === bodyOf(id);
    return { text: unedited ? "" : text, id: unedited ? id : null };
  };
  const ins = pick(f.instructions, f.instructions_template_id);
  const tone = pick(f.tone, f.tone_template_id);
  return {
    ...(toUpdate(f, reasoning) as Required<AgentUpdate>), slug: f.slug, instructions: ins.text, tone: tone.text,
    instructions_template_id: ins.id, tone_template_id: tone.id, is_orchestrator: f.is_orchestrator,
  };
}

/** Field paths the server can report errors on. Other server errors are shown as a page-level alert. */
export const AGENT_FIELD_PATHS = new Set([
  "name", "slug", "description", "instructions", "tone", "languages", "model_name",
  "voice.model", "voice.speaker", "voice.pace", "voice.pitch", "voice.loudness",
  "model_params.temperature", "model_params.top_p", "model_params.max_tokens", "model_params.reasoning_effort",
]);
