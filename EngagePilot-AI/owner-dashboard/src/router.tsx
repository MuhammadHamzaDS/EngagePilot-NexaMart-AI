import {
  createBrowserRouter,
  Navigate,
} from "react-router-dom";

import { GuestRoute } from "./auth/GuestRoute";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { AppShell } from "./components/layout/AppShell";
import { AgentChatPage } from "./pages/AgentChatPage";
import { CapabilitiesPage } from "./pages/CapabilitiesPage";
import { ConnectionDetailPage } from "./pages/ConnectionDetailPage";
import { ConnectionNewPage } from "./pages/ConnectionNewPage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { ConversationDetailPage } from "./pages/ConversationDetailPage";
import { ConversationsPage } from "./pages/ConversationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { WhatsAppMonitoringPage } from "./pages/WhatsAppMonitoringPage";
import { KnowledgeDetailPage } from "./pages/KnowledgeDetailPage";
import { KnowledgeNewPage } from "./pages/KnowledgeNewPage";
import { KnowledgePage } from "./pages/KnowledgePage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ShopifyConnectionResultPage } from "./pages/ShopifyConnectionResultPage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Navigate to="/dashboard" replace />,
  },
  {
    path: "/login",
    element: (
      <GuestRoute>
        <LoginPage />
      </GuestRoute>
    ),
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          {
            path: "/dashboard",
            element: <DashboardPage />,
          },
          {
            path: "/whatsapp-monitoring",
            element: <WhatsAppMonitoringPage />,
          },
          {
            path: "/connections",
            element: <ConnectionsPage />,
          },
          {
            path: "/connections/new",
            element: <ConnectionNewPage />,
          },
          {
            path: "/connections/shopify/result",
            element: <ShopifyConnectionResultPage />,
          },
          {
            path: "/connections/:connectionId",
            element: <ConnectionDetailPage />,
          },
          {
            path: "/agent-chat",
            element: <AgentChatPage />,
          },
          {
            path: "/conversations",
            element: <ConversationsPage />,
          },
          {
            path: "/conversations/:conversationId",
            element: <ConversationDetailPage />,
          },
          {
            path: "/capabilities",
            element: <CapabilitiesPage />,
          },
          {
            path: "/knowledge",
            element: <KnowledgePage />,
          },
          {
            path: "/knowledge/new",
            element: <KnowledgeNewPage />,
          },
          {
            path: "/knowledge/:documentId",
            element: <KnowledgeDetailPage />,
          },
          {
            path: "/settings",
            element: <SettingsPage />,
          },
        ],
      },
    ],
  },
  {
    path: "*",
    element: <NotFoundPage />,
  },
]);
