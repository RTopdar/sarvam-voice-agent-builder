// RTK Query endpoint for the speakers available for a voice model.
import { baseApi } from "../../api/baseApi";
import type { VoiceModel, VoiceOption } from "../../types/api";

/** Speaker list for one voice model. RTK Query caches it per model. */
export const voicesApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listVoices: b.query<VoiceOption[], VoiceModel>({ query: (model) => `/admin/voices?model=${encodeURIComponent(model)}` }),
  }),
});

export const { useListVoicesQuery } = voicesApi;
