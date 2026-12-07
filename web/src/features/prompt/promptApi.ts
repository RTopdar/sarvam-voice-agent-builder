// RTK Query mutation that asks the server how many tokens an agent's prompt uses.
import { baseApi } from "../../api/baseApi";
import type { PromptPreview, PromptPreviewRequest } from "../../types/api";

/** Prompt preview endpoint, exposed as a mutation so the cache never keeps a preview. */
export const promptApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    // A mutation: previews are never cached, and the hook only reflects the latest call, so stale responses are dropped.
    previewPrompt: b.mutation<PromptPreview, PromptPreviewRequest>({
      query: (body) => ({ url: "/admin/prompt-preview", method: "POST", body }),
    }),
  }),
});

export const { usePreviewPromptMutation } = promptApi;
