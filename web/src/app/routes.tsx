// Route table. Feature pages are lazy-loaded; the guards decide whether a URL renders the login pages or the admin shell.
import { Navigate, createBrowserRouter } from "react-router";
import { LoginPage } from "../features/auth/LoginPage";
import { PublicOnly } from "../features/auth/PublicOnly";
import { RequireAdmin } from "../features/auth/RequireAdmin";
import { SignupPage } from "../features/auth/SignupPage";
import { Layout } from "./Layout";

const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({
  Component: (await load()).default,
});

/** Browser router. Login and signup sit outside the admin guard; every other page needs an admin session. */
export const router = createBrowserRouter([
  {
    element: <PublicOnly />,
    children: [
      { path: "/login", element: <LoginPage /> },
      { path: "/signup", element: <SignupPage /> },
    ],
  },
  {
    element: <RequireAdmin />,
    children: [
      {
        element: <Layout />,
        children: [
          { index: true, element: <Navigate to="/apps" replace /> },
          { path: "apps", lazy: page(() => import("../features/apps/AppsPage")) },
          { path: "apps/:appId", lazy: page(() => import("../features/apps/AppDetailPage")) },
          { path: "apps/:appId/agents/new", lazy: page(() => import("../features/agents/AgentEditorPage")) },
          { path: "apps/:appId/agents/:agentId", lazy: page(() => import("../features/agents/AgentEditorPage")) },
          { path: "talk", lazy: page(() => import("../features/talk/TalkPage")) },
          { path: "talk/:appId", lazy: page(() => import("../features/talk/TalkPage")) },
          { path: "conversations", lazy: page(() => import("../features/conversations/ConversationsPage")) },
          { path: "conversations/:id", lazy: page(() => import("../features/conversations/ConversationDetailPage")) },
          { path: "templates", lazy: page(() => import("../features/templates/TemplatesPage")) },
          { path: "prices", lazy: page(() => import("../features/prices/PricesPage")) },
          { path: "latency", lazy: page(() => import("../features/latency/LatencyPage")) },
          { path: "*", lazy: page(() => import("./NotFoundPage")) },
        ],
      },
    ],
  },
]);
