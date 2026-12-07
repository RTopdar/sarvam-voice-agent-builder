// RTK Query endpoints for latency stats, per-model daily series, and the probe run that measures models directly.
import { baseApi } from "../../api/baseApi";
import type { LatencyPoint, LatencyStats } from "../../types/api";

export interface LatencyFilters {
  source: string;
  stage: string;
  days: number;
}
export interface ProbeRequest {
  model_ids: string[];
  runs: number;
}

/** Latency endpoints. A probe run invalidates the Latency tag, so the dashboards refetch. */
export const latencyApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listLatency: b.query<LatencyStats[], LatencyFilters>({
      query: ({ source, stage, days }) => {
        const q = new URLSearchParams({ days: String(days) });
        if (source) q.set("source", source);
        if (stage) q.set("stage", stage);
        return `/admin/latency?${q}`;
      },
      providesTags: ["Latency"],
    }),
    latencySeries: b.query<LatencyPoint[], { model_id: string; days: number }>({
      query: ({ model_id, days }) => `/admin/latency/series?${new URLSearchParams({ model_id, days: String(days) })}`,
      providesTags: ["Latency"],
    }),
    // A probe can run for minutes; RTK Query never retries mutations, so this is sent once.
    runProbes: b.mutation<LatencyStats[], ProbeRequest>({
      query: (body) => ({ url: "/admin/latency/probe", method: "POST", body }),
      invalidatesTags: ["Latency"],
    }),
  }),
});

export const { useListLatencyQuery, useLatencySeriesQuery, useRunProbesMutation } = latencyApi;
