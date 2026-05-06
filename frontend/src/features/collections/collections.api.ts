import api from "@/lib/axios";
import type { KnowledgeBase } from "@/types/models";

export async function getCollections(): Promise<KnowledgeBase[]> {
  const res = await api.get<KnowledgeBase[]>("/collections/");
  return res.data;
}

export async function createCollection(data: {
  name: string;
  description?: string;
}): Promise<KnowledgeBase> {
  const res = await api.post<KnowledgeBase>("/collections/", data);
  return res.data;
}

export async function deleteCollection(id: string): Promise<void> {
  await api.delete(`/collections/${id}`);
}
