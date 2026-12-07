// Mirrors src/vap/schemas/*. UUIDs, datetimes and decimals arrive as strings.
export type VoiceModel = "bulbul:v4-flash" | "bulbul:v3";
export type TemplateKind = "instructions" | "tone";
export type PriceUnit = "token_in" | "token_cached" | "token_out" | "stt_second" | "tts_char";

export interface App {
  id: string;
  name: string;
  slug: string;
  general_instruction: string;
  default_language: string;
  orchestrator_agent_id: string | null;
  history_window: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  agent_count: number;
  ready: boolean;
}
export interface AppCreate {
  name: string;
  slug: string;
  general_instruction?: string;
  default_language?: string;
  history_window?: number;
}
export type AppUpdate = Partial<Omit<AppCreate, "slug">>;

export interface VoiceConfig {
  model: VoiceModel;
  speaker: string;
  pace?: number;
  pitch?: number;
  loudness?: number;
}
export interface VoiceOption {
  speaker: string;
  label: string;
  languages: string[];
  style: string | null;
}
export interface ModelParams {
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_effort?: string;
}
export interface Agent {
  id: string;
  app_id: string;
  name: string;
  slug: string;
  description: string;
  instructions: string;
  tone: string;
  languages: string[];
  voice: VoiceConfig;
  model_name: string;
  model_params: ModelParams;
  is_orchestrator: boolean;
  source_template_id: string | null;
  version: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}
export interface AgentCreate {
  name: string;
  slug: string;
  description: string;
  instructions: string;
  tone: string;
  languages: string[];
  voice: VoiceConfig;
  model_name: string;
  model_params: ModelParams;
  is_orchestrator?: boolean;
  instructions_template_id?: string | null;
  tone_template_id?: string | null;
}
export type AgentUpdate = Partial<Omit<AgentCreate, "slug" | "is_orchestrator" | "instructions_template_id" | "tone_template_id">>;

export interface Template {
  id: string;
  name: string;
  kind: TemplateKind;
  body: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface ReasoningInfo {
  can_disable: boolean | null;
  default_on: boolean | null;
  efforts: string[];
  default_effort: string | null;
}
export interface ModelOption {
  id: string;
  display_name: string;
  context_length: number | null;
  supports_tools: boolean;
  access: string;
  beta: boolean;
  reasoning: ReasoningInfo | null;
  default_parameters: Record<string, unknown>;
  prices: Partial<Record<PriceUnit, string>>;
  price_known: boolean;
  warnings: string[];
  stale: boolean;
}

export interface GapStats {
  n: number;
  p50: number | null;
  p90: number | null;
  p95: number | null;
}
export interface LatencyStats {
  model_id: string;
  stage: string;
  source: string;
  n: number;
  ok_rate: number;
  ttft_p50: number | null;
  ttft_p90: number | null;
  ttft_p95: number | null;
  total_p50: number | null;
  total_p90: number | null;
  total_p95: number | null;
  tokens_per_s_p50: number | null;
  over_budget: boolean;
  budget_ms?: number | null; // configured response-gap budget
  // e2e rows only; null for every other stage. over_budget judges later_turns.p90.
  first_turn: GapStats | null;
  later_turns: GapStats | null;
}

export interface PromptPreviewRequest {
  app_id: string;
  instructions: string;
  tone: string;
}
export interface PromptPreview {
  layers: { name: string; text_chars: number; tokens: number }[];
  total_tokens: number;
  encoding: "o200k_base";
  estimate: true;
}

export type PlanTier = "pay_as_you_go" | "pro" | "growth" | "business";
export interface Price {
  id: string;
  model_id: string;
  unit: PriceUnit;
  plan_tier: PlanTier;
  inr_per_unit: string;
  effective_from: string;
  effective_to: string | null;
  source_note: string;
}
export type PriceCreate = Omit<Price, "id" | "effective_to"> & { effective_to?: string | null };
export type PriceUpdate = Partial<Pick<Price, "inr_per_unit" | "effective_to" | "source_note">>;

export interface LatencyPoint {
  day: string;
  ttft_p50: number | null;
  ttft_p95: number | null;
  n: number;
}

export interface UsageItem {
  stage: string;
  model_id: string;
  units: Record<string, number>;
  cost_inr: string | null;
  estimated: boolean;
}
export interface TurnLatency {
  eos_ms?: number | null;
  stt_ms?: number | null;
  llm_ttft_ms?: number | null;
  tts_ttfb_ms?: number | null;
  gap_ms?: number | null;
  greet_ms?: number | null;
}
