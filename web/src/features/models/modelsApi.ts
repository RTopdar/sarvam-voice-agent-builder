import { baseApi } from "../../api/baseApi";
import type { ModelOption } from "../../types/api";

export const modelsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listModels: b.query<ModelOption[], void>({ query: () => "/admin/models", providesTags: ["Model"] }),
  }),
});

export const { useListModelsQuery } = modelsApi;
