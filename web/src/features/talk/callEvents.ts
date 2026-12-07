// Mirrors vap.runtime.events.ServerEvent; Decimal fields arrive as strings.
import type { TurnLatency, UsageItem } from "../../types/api";

export interface AgentRef { id: string; name: string }
export type ErrorCode =
  | "unsupported" | "bad_message" | "stt_unavailable" | "llm_failed" | "tts_failed" | "limit_reached"
  | "internal" | "auth_failed";
export type CallEndReason = "client_end" | "max_duration" | "idle" | "auth_expired" | "server_error";

export type ServerEvent =
  | { type: "ready"; conversation_id: string; output_sample_rate: number; max_call_s: number }
  | { type: "speech.start" }
  | { type: "speech.end" }
  | { type: "transcript.partial"; utterance_id: number; text: string }
  | { type: "transcript.final"; utterance_id: number; text: string; language: string | null }
  | { type: "agent.text.delta"; turn_id: string; agent_id: string; text: string }
  | { type: "handoff"; turn_id: string; from_agent: AgentRef; to_agent: AgentRef; announcement: string }
  | { type: "audio.start"; turn_id: string; agent_id: string }
  | { type: "audio.stop"; turn_id: string; reason: "done" | "barge_in" }
  | { type: "turn.done"; turn_id: string; usage: UsageItem[]; cost_inr: string | null; latency: TurnLatency; interrupted: boolean }
  | { type: "auth.expiring"; expires_in_s: number }
  | { type: "error"; code: ErrorCode; message: string }
  | { type: "call.ended"; reason: CallEndReason };

/** Messages the client sends: the auth handshake, a refreshed token, or a request to end the call. */
export type ClientMsg =
  | { type: "auth"; token: string; app_id: string }
  | { type: "auth.refresh"; token: string }
  | { type: "end" };
