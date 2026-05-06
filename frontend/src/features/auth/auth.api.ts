import api from "@/lib/axios";
import type { RegisterResponse, TokenResponse } from "@/types/api";
import type { User } from "@/types/models";

export async function register(data: {
  org_name: string;
  email: string;
  password: string;
  full_name?: string;
}): Promise<RegisterResponse> {
  const res = await api.post<RegisterResponse>("/auth/register", data);
  return res.data;
}

export async function login(data: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  const res = await api.post<TokenResponse>("/auth/login", data);
  return res.data;
}

export async function logout(): Promise<void> {
  await api.post("/auth/logout");
}

export async function getMe(): Promise<User> {
  const res = await api.get<User>("/auth/me");
  return res.data;
}
