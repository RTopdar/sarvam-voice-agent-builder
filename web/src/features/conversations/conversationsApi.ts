import { baseApi } from "../../api/baseApi";

export interface TurnLatency {
  eos_ms: number | null; stt_ms: number | null; llm_ttft_ms: number | null;
  tts_ttfb_ms: number | null; gap_ms: number | null; greet_ms: number | null;
}
export interface UsageItem { stage: string; model_id: string; units: Record<string, number>; cost_inr: string | null; estimated: boolean }
export interface ConversationSummary {
  id: string; app_id: string; app_name: string; user_id: string; started_at: string; ended_at: string | null;
  ended_reason: string | null; duration_ms: number | null; turns: number; interrupted_turns: number; handoff_count: number;
  cost_inr: string | null; price_known: boolean;
}
export interface MessageRead {
  id: string; role: string; agent_name: string | null; text: string; interrupted: boolean;
  input_tokens: number | null; output_tokens: number | null; reasoning_tokens: number | null; created_at: string;
}
export interface TurnRead { id: string; index: number; kind: string; interrupted: boolean; latency: TurnLatency; usage: UsageItem[]; cost_inr: string | null }
export interface HandoffRead { run_id: string; from_agent: string; to_agent: string; issue_summary: string; announcement: string; confirmed: boolean | null }
export interface ConversationDetail {
  summary: ConversationSummary; messages: MessageRead[]; turns: TurnRead[]; handoffs: HandoffRead[];
}
export interface ConversationFilters { app_id: string; limit: number; offset: number }

export const conversationsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listConversations: b.query<ConversationSummary[], ConversationFilters>({
      query: ({ app_id, limit, offset }) => {
        const q = new URLSearchParams({ limit: String(limit), offset: String(offset) });
        if (app_id) q.set("app_id", app_id);
        return `/admin/conversations?${q}`;
      },
      providesTags: ["Conversation"],
    }),
    getConversation: b.query<ConversationDetail, string>({
      query: (id) => `/admin/conversations/${id}`,
      providesTags: ["Conversation"],
    }),
  }),
});

export const { useListConversationsQuery, useGetConversationQuery } = conversationsApi;
