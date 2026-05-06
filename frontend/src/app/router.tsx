import { createBrowserRouter } from "react-router-dom";
import { AppLayout } from "@/components/Layout/AppLayout";
import { ProtectedRoute } from "@/components/Layout/ProtectedRoute";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { CollectionsPage } from "@/features/collections/CollectionsPage";
import { DocumentsPage } from "@/features/documents/DocumentsPage";
import { ChatPage } from "@/features/chat/ChatPage";
import { AdminPage } from "@/features/admin/AdminPage";

export const router = createBrowserRouter([
  {
    path: "/login",
    element: <LoginPage />,
  },
  {
    path: "/register",
    element: <RegisterPage />,
  },
  {
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      { path: "/", element: <DashboardPage /> },
      { path: "/dashboard", element: <DashboardPage /> },
      { path: "/collections", element: <CollectionsPage /> },
      { path: "/collections/:id/documents", element: <DocumentsPage /> },
      { path: "/collections/:id/chat", element: <ChatPage /> },
      { path: "/admin", element: <AdminPage /> },
    ],
  },
]);
