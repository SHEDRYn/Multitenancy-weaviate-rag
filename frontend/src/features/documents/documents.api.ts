import api from "@/lib/axios";
import { useQuery } from "@tanstack/react-query";
import type { Document, DocumentStatus } from "@/types/models";
import type { UploadResponse } from "@/types/api";

export async function getDocuments(kbId: string): Promise<Document[]> {
  const res = await api.get<Document[]>(`/documents/?kb_id=${kbId}`);
  return res.data;
}

export async function uploadDocuments(
  kbId: string,
  files: File[]
): Promise<UploadResponse[]> {
  const form = new FormData();
  form.append("kb_id", kbId);
  files.forEach((f) => form.append("files", f));
  const res = await api.post<UploadResponse[]>("/documents/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function deleteDocument(docId: string): Promise<void> {
  await api.delete(`/documents/${docId}`);
}

export async function getDocumentStatus(docId: string): Promise<DocumentStatus> {
  const res = await api.get<DocumentStatus>(`/documents/${docId}/status`);
  return res.data;
}

export function useDocumentStatus(docId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["doc-status", docId],
    queryFn: () => getDocumentStatus(docId),
    enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "completed" || status === "failed" ? false : 2000;
    },
  });
}
