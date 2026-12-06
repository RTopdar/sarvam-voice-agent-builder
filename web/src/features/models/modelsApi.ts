import { baseApi } from "../../api/baseApi";
import type { LatencyStats, ModelOption } from "../../types/api";

export const modelsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listModels: b.query<ModelOption[], void>({ query: () => "/admin/models", providesTags: ["Model"] }),
    probeStats: b.query<LatencyStats[], void>({
      query: () => "/admin/latency?source=probe&stage=llm",
      providesTags: ["Latency"],
    }),
    runProbe: b.mutation<LatencyStats[], string>({
      query: (modelId) => ({ url: "/admin/latency/probe", method: "POST", body: { model_ids: [modelId], runs: 3 } }),
      invalidatesTags: ["Latency"],
    }),
  }),
});

export const { useListModelsQuery, useProbeStatsQuery, useRunProbeMutation } = modelsApi;
