import { baseApi } from "../../api/baseApi";
import type { VoiceModel, VoiceOption } from "../../types/api";

export const voicesApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listVoices: b.query<VoiceOption[], VoiceModel>({ query: (model) => `/admin/voices?model=${encodeURIComponent(model)}` }),
  }),
});

export const { useListVoicesQuery } = voicesApi;
