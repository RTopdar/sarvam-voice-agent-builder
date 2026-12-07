// RTK Query endpoints for apps: list, read, create and update.
import { baseApi } from "../../api/baseApi";
import type { App, AppCreate, AppUpdate } from "../../types/api";

/** App endpoints. Create and update invalidate the App tag, so the list and detail views refetch. */
export const appsApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listApps: b.query<App[], void>({ query: () => "/admin/apps", providesTags: ["App"] }),
    getApp: b.query<App, string>({ query: (id) => `/admin/apps/${id}`, providesTags: ["App"] }),
    createApp: b.mutation<App, AppCreate>({
      query: (body) => ({ url: "/admin/apps", method: "POST", body }),
      invalidatesTags: ["App"],
    }),
    updateApp: b.mutation<App, { id: string; body: AppUpdate }>({
      query: ({ id, body }) => ({ url: `/admin/apps/${id}`, method: "PATCH", body }),
      invalidatesTags: ["App"],
    }),
  }),
});

export const { useListAppsQuery, useGetAppQuery, useCreateAppMutation, useUpdateAppMutation } = appsApi;
