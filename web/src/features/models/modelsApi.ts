// RTK Query endpoint for the model catalog, with each model's prices, reasoning options and warnings.
import { baseApi } from "../../api/baseApi";
import type { ModelOption } from "../../types/api";

/** Model catalog endpoint. Price edits invalidate it, so the prices shown here stay current. */
export const modelsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listModels: b.query<ModelOption[], void>({ query: () => "/admin/models", providesTags: ["Model"] }),
  }),
});

export const { useListModelsQuery } = modelsApi;
