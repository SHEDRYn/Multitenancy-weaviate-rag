import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Plus, Database, FileText, Trash2, MessageSquare } from "lucide-react";
import { toast } from "sonner";
import { getCollections, createCollection, deleteCollection } from "./collections.api";
import { formatDate } from "@/lib/utils";
import type { KnowledgeBase } from "@/types/models";

export function CollectionsPage() {
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const navigate = useNavigate();
  const qc = useQueryClient();

  const { data: collections = [], isLoading } = useQuery({
    queryKey: ["collections"],
    queryFn: getCollections,
  });

  const createMut = useMutation({
    mutationFn: createCollection,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["collections"] });
      setShowCreate(false);
      setNewName("");
      setNewDesc("");
      toast.success("База знаний создана");
    },
    onError: () => toast.error("Ошибка создания базы знаний"),
  });

  const deleteMut = useMutation({
    mutationFn: deleteCollection,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["collections"] });
      toast.success("База знаний удалена");
    },
    onError: () => toast.error("Ошибка удаления"),
  });

  const handleCreate = () => {
    if (!newName.trim()) return;
    createMut.mutate({ name: newName.trim(), description: newDesc.trim() || undefined });
  };

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Базы знаний</h1>
          <p className="text-gray-500 mt-1">Управляйте коллекциями документов</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
        >
          <Plus size={16} />
          Создать
        </button>
      </div>

      {/* Модальное окно создания */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 w-full max-w-md shadow-xl">
            <h2 className="text-lg font-semibold mb-4">Новая база знаний</h2>
            <div className="space-y-3">
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Название"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <textarea
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder="Описание (необязательно)"
                rows={3}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
              />
            </div>
            <div className="flex gap-3 mt-4">
              <button
                onClick={handleCreate}
                disabled={!newName.trim() || createMut.isPending}
                className="flex-1 bg-blue-600 text-white py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
              >
                {createMut.isPending ? "Создание..." : "Создать"}
              </button>
              <button
                onClick={() => setShowCreate(false)}
                className="flex-1 border border-gray-300 py-2 rounded-lg text-sm text-gray-600 hover:bg-gray-50"
              >
                Отмена
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Список */}
      {isLoading ? (
        <div className="text-center py-12 text-gray-400">Загрузка...</div>
      ) : collections.length === 0 ? (
        <div className="text-center py-12">
          <Database size={48} className="mx-auto text-gray-300 mb-4" />
          <p className="text-gray-500">Нет баз знаний. Создайте первую!</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {collections.map((kb: KnowledgeBase) => (
            <div key={kb.id} className="bg-white rounded-xl border border-gray-200 p-6 hover:border-blue-300 transition-colors">
              <div className="flex items-start justify-between mb-3">
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-gray-900 truncate">{kb.name}</h3>
                  {kb.description && (
                    <p className="text-sm text-gray-500 mt-1 line-clamp-2">{kb.description}</p>
                  )}
                </div>
                <button
                  onClick={() => deleteMut.mutate(kb.id)}
                  className="ml-2 text-gray-400 hover:text-red-500 transition-colors flex-shrink-0"
                  title="Удалить"
                >
                  <Trash2 size={16} />
                </button>
              </div>

              <div className="flex items-center gap-4 text-xs text-gray-500 mb-4">
                <span className="flex items-center gap-1">
                  <FileText size={12} /> {kb.doc_count} документов
                </span>
                <span>{kb.total_chunks} чанков</span>
              </div>

              <p className="text-xs text-gray-400 mb-4">{formatDate(kb.created_at)}</p>

              <div className="flex gap-2">
                <button
                  onClick={() => navigate(`/collections/${kb.id}/documents`)}
                  className="flex-1 flex items-center justify-center gap-1 border border-gray-200 py-1.5 rounded-lg text-xs text-gray-600 hover:bg-gray-50"
                >
                  <FileText size={12} /> Документы
                </button>
                <button
                  onClick={() => navigate(`/collections/${kb.id}/chat`)}
                  className="flex-1 flex items-center justify-center gap-1 bg-blue-50 text-blue-700 py-1.5 rounded-lg text-xs font-medium hover:bg-blue-100"
                >
                  <MessageSquare size={12} /> Чат
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
