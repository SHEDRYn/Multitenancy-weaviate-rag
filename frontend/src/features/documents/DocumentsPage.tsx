import { useCallback, useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useDropzone } from "react-dropzone";
import { Upload, Trash2, FileText } from "lucide-react";
import { toast } from "sonner";
import { getDocuments, uploadDocuments, deleteDocument } from "./documents.api";
import { DocumentStatusBadge } from "./DocumentStatusBadge";
import { formatDate, formatFileSize } from "@/lib/utils";
import type { Document } from "@/types/models";

const ACCEPTED = {
  "application/pdf": [".pdf"],
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  "text/plain": [".txt"],
};

function DocumentRow({ doc, onDelete }: { doc: Document; onDelete: () => void }) {
  // Polling пока документ в процессе
  const isProcessing = doc.status === "pending" || doc.status === "processing";
  const { data: status } = useQuery({
    queryKey: ["doc-status", doc.id],
    queryFn: async () => {
      const res = await import("./documents.api").then((m) => m.getDocumentStatus(doc.id));
      return res;
    },
    enabled: isProcessing,
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "completed" || s === "failed" ? false : 2000;
    },
  });

  const currentStatus = (status?.status ?? doc.status) as Document["status"];

  return (
    <tr className="border-b border-gray-100 hover:bg-gray-50">
      <td className="py-3 px-4">
        <div className="flex items-center gap-2">
          <FileText size={16} className="text-gray-400 flex-shrink-0" />
          <span className="text-sm text-gray-700 truncate max-w-xs">{doc.original_filename}</span>
        </div>
      </td>
      <td className="py-3 px-4 text-sm text-gray-500">{formatFileSize(doc.file_size)}</td>
      <td className="py-3 px-4">
        <DocumentStatusBadge status={currentStatus} />
      </td>
      <td className="py-3 px-4 text-sm text-gray-500">
        {status?.chunk_count ?? doc.chunk_count ?? "—"}
      </td>
      <td className="py-3 px-4 text-sm text-gray-400">{formatDate(doc.created_at)}</td>
      <td className="py-3 px-4">
        <button
          onClick={onDelete}
          className="text-gray-400 hover:text-red-500 transition-colors"
        >
          <Trash2 size={16} />
        </button>
      </td>
    </tr>
  );
}

export function DocumentsPage() {
  const { id: kbId } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [uploading, setUploading] = useState(false);

  const { data: docs = [], isLoading } = useQuery({
    queryKey: ["documents", kbId],
    queryFn: () => getDocuments(kbId!),
    enabled: !!kbId,
    refetchInterval: 5000,  // обновляем список каждые 5 сек
  });

  const deleteMut = useMutation({
    mutationFn: deleteDocument,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["documents", kbId] });
      toast.success("Документ удалён");
    },
  });

  const onDrop = useCallback(
    async (files: File[]) => {
      if (!kbId || uploading) return;
      setUploading(true);
      try {
        await uploadDocuments(kbId, files);
        qc.invalidateQueries({ queryKey: ["documents", kbId] });
        toast.success(`${files.length} файл(ов) загружено, обработка началась`);
      } catch {
        toast.error("Ошибка загрузки файлов");
      } finally {
        setUploading(false);
      }
    },
    [kbId, uploading, qc]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED,
    maxSize: 50 * 1024 * 1024,
    disabled: uploading,
  });

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Документы</h1>
        <p className="text-gray-500 mt-1">Загрузите PDF, DOCX или TXT файлы</p>
      </div>

      {/* Drag & drop зона */}
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors mb-8 ${
          isDragActive
            ? "border-blue-400 bg-blue-50"
            : "border-gray-300 hover:border-blue-300 hover:bg-gray-50"
        } ${uploading ? "opacity-50 cursor-not-allowed" : ""}`}
      >
        <input {...getInputProps()} />
        <Upload size={40} className="mx-auto text-gray-400 mb-3" />
        {uploading ? (
          <p className="text-sm text-blue-600 font-medium">Загрузка...</p>
        ) : isDragActive ? (
          <p className="text-sm text-blue-600 font-medium">Отпустите файлы здесь</p>
        ) : (
          <>
            <p className="text-sm text-gray-600 font-medium">
              Перетащите файлы или нажмите для выбора
            </p>
            <p className="text-xs text-gray-400 mt-1">PDF, DOCX, TXT · до 50 МБ</p>
          </>
        )}
      </div>

      {/* Таблица документов */}
      {isLoading ? (
        <div className="text-center py-8 text-gray-400">Загрузка...</div>
      ) : docs.length === 0 ? (
        <div className="text-center py-8">
          <FileText size={40} className="mx-auto text-gray-300 mb-3" />
          <p className="text-gray-500 text-sm">Документов нет. Загрузите первый!</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <table className="w-full">
            <thead className="bg-gray-50 text-xs text-gray-500 uppercase">
              <tr>
                <th className="text-left py-3 px-4">Файл</th>
                <th className="text-left py-3 px-4">Размер</th>
                <th className="text-left py-3 px-4">Статус</th>
                <th className="text-left py-3 px-4">Чанков</th>
                <th className="text-left py-3 px-4">Дата</th>
                <th className="py-3 px-4"></th>
              </tr>
            </thead>
            <tbody>
              {docs.map((doc: Document) => (
                <DocumentRow
                  key={doc.id}
                  doc={doc}
                  onDelete={() => deleteMut.mutate(doc.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
