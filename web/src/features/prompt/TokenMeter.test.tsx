import { render, screen, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { afterEach, expect, it, vi } from "vitest";
import { makeStore } from "../../app/store";
import { json, stubApi } from "../../test/utils";
import { TokenMeter } from "./TokenMeter";

afterEach(() => vi.unstubAllGlobals());
const preview = { layers: [{ name: "agent", text_chars: 4, tokens: 7 }], total_tokens: 7, encoding: "o200k_base", estimate: true };
const store = makeStore();
const ui = (instructions: string) => (
  <Provider store={store}><TokenMeter appId="a1" instructions={instructions} tone="" /></Provider>
);

it("token meter calls preview once after debounce", async () => {
  const calls = stubApi({ "POST /admin/prompt-preview": () => json(preview) });
  const { rerender } = render(ui("a"));
  await screen.findByText(/estimate \(tiktoken o200k_base\)/);
  calls.length = 0;
  rerender(ui("ab"));
  rerender(ui("abc"));
  rerender(ui("नमस्ते"));
  await new Promise((r) => setTimeout(r, 700));
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(JSON.parse(calls[0]!.body)).toMatchObject({ app_id: "a1", instructions: "नमस्ते" });
  expect(screen.getByText("agent")).toBeInTheDocument();
});

it("token meter shows tokenizer unavailable", async () => {
  stubApi({ "POST /admin/prompt-preview": () => json({ detail: "Tokenizer unavailable" }, 503) });
  render(ui("a"));
  expect(await screen.findByText("Tokenizer unavailable")).toBeInTheDocument();
});

it("token meter ignores an earlier slow response that arrives late", async () => {
  let n = 0;
  const reply = (total: number) => json({ ...preview, total_tokens: total, layers: [{ name: "agent", text_chars: 1, tokens: total }] });
  stubApi({
    "POST /admin/prompt-preview": async () => {
      if (n++ === 0) { await new Promise((r) => setTimeout(r, 900)); return reply(111); }
      return reply(222);
    },
  });
  const s = makeStore();
  const view = (i: string) => <Provider store={s}><TokenMeter appId="a1" instructions={i} tone="" /></Provider>;
  const { rerender } = render(view("a"));
  await new Promise((r) => setTimeout(r, 100));
  rerender(view("b"));
  await screen.findAllByText("222", {}, { timeout: 2000 });
  await new Promise((r) => setTimeout(r, 1000));
  expect(screen.queryByText("111")).toBeNull();
  expect(screen.getAllByText("222").length).toBeGreaterThan(0);
});
