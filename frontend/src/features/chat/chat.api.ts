import { fetchEventSource } from "@microsoft/fetch-event-source";
import { useAuthStore } from "@/features/auth/auth.store";
import type { QuerySource, QueryHistoryItem } from "@/types/models";
import api from "@/lib/axios";

export async function streamQuery(
  kbId: string,
  question: string,
  onChunk: (text: string) => void,
  onSources: (sources: QuerySource[]) => void,
  onError: (err: string) => void,
  signal: AbortSignal,
): Promise<void> {
  const token = useAuthStore.getState().accessToken;

  await fetchEventSource("/api/v1/query/", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ knowledge_base_id: kbId, question }),
    signal,
    onmessage(event) {
      try {
        const data = JSON.parse(event.data) as { type: string; content?: string; sources?: QuerySource[] };
        if (data.type === "chunk" && data.content) {
          onChunk(data.content);
        } else if (data.type === "sources" && data.sources) {
          onSources(data.sources);
        }
      } catch {
        // игнорируем невалидные чанки
      }
    },
    onerror(err) {
      onError(String(err));
      throw err;
    },
  });
}

export async function getQueryHistory(kbId: string): Promise<QueryHistoryItem[]> {
  const res = await api.get<QueryHistoryItem[]>(`/query/history?kb_id=${kbId}&limit=50`);
  return res.data;
}
