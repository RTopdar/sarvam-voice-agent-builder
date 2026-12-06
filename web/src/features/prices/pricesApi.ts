import { baseApi } from "../../api/baseApi";
import type { Price, PriceCreate, PriceUpdate } from "../../types/api";

export const pricesApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    listPrices: b.query<Price[], void>({ query: () => "/admin/prices", providesTags: ["Price"] }),
    createPrice: b.mutation<Price, PriceCreate>({
      query: (body) => ({ url: "/admin/prices", method: "POST", body }),
      invalidatesTags: ["Price", "Model"],
    }),
    updatePrice: b.mutation<Price, { id: string; body: PriceUpdate }>({
      query: ({ id, body }) => ({ url: `/admin/prices/${id}`, method: "PATCH", body }),
      invalidatesTags: ["Price", "Model"],
    }),
  }),
});

export const { useListPricesQuery, useCreatePriceMutation, useUpdatePriceMutation } = pricesApi;
