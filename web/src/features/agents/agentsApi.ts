// RTK Query endpoints for agents, including creating, updating, deactivating and switching the orchestrator.
import { baseApi } from "../../api/baseApi";
import type { Agent, AgentCreate, AgentUpdate } from "../../types/api";

/** Agent endpoints. Mutations also invalidate the App tag, because agent counts and readiness show on app pages. */
export const agentsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listAgents: b.query<Agent[], string>({ query: (appId) => `/admin/apps/${appId}/agents`, providesTags: ["Agent"] }),
    getAgent: b.query<Agent, string>({ query: (id) => `/admin/agents/${id}`, providesTags: ["Agent"] }),
    createAgent: b.mutation<Agent, { appId: string; body: AgentCreate }>({
      query: ({ appId, body }) => ({ url: `/admin/apps/${appId}/agents`, method: "POST", body }),
      invalidatesTags: ["Agent", "App"],
    }),
    updateAgent: b.mutation<Agent, { id: string; body: AgentUpdate }>({
      query: ({ id, body }) => ({ url: `/admin/agents/${id}`, method: "PATCH", body }),
      invalidatesTags: ["Agent", "App"],
    }),
    deactivateAgent: b.mutation<void, string>({
      query: (id) => ({ url: `/admin/agents/${id}`, method: "DELETE" }),
      invalidatesTags: ["Agent", "App"],
    }),
    switchOrchestrator: b.mutation<Agent, { appId: string; agentId: string }>({
      query: ({ appId, agentId }) => ({ url: `/admin/apps/${appId}/orchestrator`, method: "POST", body: { agent_id: agentId } }),
      invalidatesTags: ["Agent", "App"],
    }),
  }),
});

export const {
  useListAgentsQuery, useGetAgentQuery, useCreateAgentMutation, useUpdateAgentMutation,
  useDeactivateAgentMutation, useSwitchOrchestratorMutation,
} = agentsApi;
