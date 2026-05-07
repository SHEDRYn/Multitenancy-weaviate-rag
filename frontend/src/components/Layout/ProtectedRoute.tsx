import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { useAuthStore } from "@/features/auth/auth.store";
import { getMe } from "@/features/auth/auth.api";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { accessToken, user, setUser, setAccessToken, logout } = useAuthStore();
  const navigate = useNavigate();
  // При рефреше страницы accessToken = null → нужно попробовать cookie-refresh
  const [initializing, setInitializing] = useState(!accessToken);

  useEffect(() => {
    if (accessToken) {
      setInitializing(false);
      if (!user) {
        getMe().then(setUser).catch(() => {
          logout();
          navigate("/login", { replace: true });
        });
      }
      return;
    }

    // Токена нет — пробуем восстановить сессию из httpOnly cookie
    axios
      .post("/api/v1/auth/refresh", {}, { withCredentials: true })
      .then(({ data }) => {
        setAccessToken(data.access_token);
        return getMe();
      })
      .then(setUser)
      .catch(() => {
        logout();
        navigate("/login", { replace: true });
      })
      .finally(() => setInitializing(false));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (initializing) return null;
  if (!accessToken) return null;
  return <>{children}</>;
}
