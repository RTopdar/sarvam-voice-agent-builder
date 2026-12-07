// RTK Query endpoints for prices. Creating or editing a price also refreshes the model catalog, since it shows prices.
import { baseApi } from "../../api/baseApi";
import type { Price, PriceCreate, PriceUpdate } from "../../types/api";

/** Price endpoints. Writes invalidate Price and Model, because model lists show prices. */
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
