import { baseApi } from "../../api/baseApi";
import type { Template, TemplateKind } from "../../types/api";

export interface TemplateInput {
  name: string;
  kind: TemplateKind;
  body: string;
  description?: string;
}

export const templatesApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listTemplates: b.query<Template[], void>({ query: () => "/admin/templates", providesTags: ["Template"] }),
    createTemplate: b.mutation<Template, TemplateInput>({
      query: (body) => ({ url: "/admin/templates", method: "POST", body }),
      invalidatesTags: ["Template"],
    }),
    updateTemplate: b.mutation<Template, { id: string; body: Partial<TemplateInput> }>({
      query: ({ id, body }) => ({ url: `/admin/templates/${id}`, method: "PATCH", body }),
      invalidatesTags: ["Template"],
    }),
    deleteTemplate: b.mutation<void, string>({
      query: (id) => ({ url: `/admin/templates/${id}`, method: "DELETE" }),
      invalidatesTags: ["Template"],
    }),
  }),
});

export const { useListTemplatesQuery, useCreateTemplateMutation, useUpdateTemplateMutation, useDeleteTemplateMutation } = templatesApi;
