import { baseApi } from "../../api/baseApi";
import type { PromptPreview, PromptPreviewRequest } from "../../types/api";

export const promptApi = baseApi.injectEndpoints({
  endpoints: (b) => ({
    // A mutation: previews are never cached, and the hook only reflects the latest call, so stale responses are dropped.
    previewPrompt: b.mutation<PromptPreview, PromptPreviewRequest>({
      query: (body) => ({ url: "/admin/prompt-preview", method: "POST", body }),
    }),
  }),
});

export const { usePreviewPromptMutation } = promptApi;
