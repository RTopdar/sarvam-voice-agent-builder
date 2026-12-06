import { baseApi } from "../../api/baseApi";
import type { Template } from "../../types/api";

export const templatesApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listTemplates: b.query<Template[], void>({ query: () => "/admin/templates", providesTags: ["Template"] }),
  }),
});

export const { useListTemplatesQuery } = templatesApi;
