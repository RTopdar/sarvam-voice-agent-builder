import { render } from "@testing-library/react";
import { Provider } from "react-redux";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";
import { makeStore } from "../app/store";

type Handler = (req: Request) => Response | Promise<Response>;
export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** Stub fetch with handlers keyed "METHOD /path" (path after /api/v1, no query). Records calls. */
export function stubApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: string }[] = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const key = `${req.method} ${new URL(req.url).pathname.replace("/api/v1", "")}`;
    calls.push({ key, body: await req.clone().text() });
    const h = routes[key];
    return h ? h(req) : json({ detail: `no stub for ${key}` }, 404);
  });
  return calls;
}

export function renderRoute(path: string, element: React.ReactNode, at: string) {
  const router = createMemoryRouter([{ path, element }, { path: "*", element: <p>elsewhere</p> }], { initialEntries: [at] });
  return render(<Provider store={makeStore()}><RouterProvider router={router} /></Provider>);
}
