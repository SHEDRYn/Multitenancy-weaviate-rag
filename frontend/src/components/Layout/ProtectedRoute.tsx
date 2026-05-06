import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuthStore } from "@/features/auth/auth.store";
import { getMe } from "@/features/auth/auth.api";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { accessToken, user, setUser, logout } = useAuthStore();
  const navigate = useNavigate();

  useEffect(() => {
    if (!accessToken) {
      navigate("/login", { replace: true });
      return;
    }
    if (!user) {
      getMe()
        .then(setUser)
        .catch(() => {
          logout();
          navigate("/login", { replace: true });
        });
    }
  }, [accessToken, user, navigate, setUser, logout]);

  if (!accessToken) return null;
  return <>{children}</>;
}
