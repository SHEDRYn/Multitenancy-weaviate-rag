import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { toast } from "sonner";
import api from "@/lib/axios";
import type { TenantInfo } from "@/types/models";
import { cn } from "@/lib/utils";

const statusColor: Record<TenantInfo["status"], string> = {
  ACTIVE: "bg-green-100 text-green-700",
  INACTIVE: "bg-yellow-100 text-yellow-700",
  OFFLOADED: "bg-orange-100 text-orange-700",
  UNKNOWN: "bg-gray-100 text-gray-500",
};

export function AdminPage() {
  const qc = useQueryClient();

  const { data: tenants = [], isLoading } = useQuery<TenantInfo[]>({
    queryKey: ["admin-tenants"],
    queryFn: async () => {
      const res = await api.get("/admin/tenants");
      return res.data;
    },
    refetchInterval: 30_000,   // автообновление каждые 30 сек
  });

  const activateMut = useMutation({
    mutationFn: (orgId: string) => api.post(`/admin/tenants/${orgId}/activate`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-tenants"] });
      toast.success("Тенант активирован");
    },
  });

  const deactivateMut = useMutation({
    mutationFn: (orgId: string) => api.post(`/admin/tenants/${orgId}/deactivate`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-tenants"] });
      toast.success("Тенант деактивирован");
    },
  });

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Администрирование</h1>
        <p className="text-gray-500 mt-1">
          Управление состояниями тенантов Weaviate · обновляется каждые 30 сек
        </p>
      </div>

      {isLoading ? (
        <div className="text-center py-12 text-gray-400">Загрузка...</div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <table className="w-full">
            <thead className="bg-gray-50 text-xs text-gray-500 uppercase">
              <tr>
                <th className="text-left py-3 px-4">Организация</th>
                <th className="text-left py-3 px-4">Тариф</th>
                <th className="text-left py-3 px-4">Статус тенанта</th>
                <th className="text-left py-3 px-4">Действия</th>
              </tr>
            </thead>
            <tbody>
              {tenants.map((t) => (
                <tr key={t.org_id} className="border-b border-gray-100 hover:bg-gray-50">
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      <Activity size={14} className="text-gray-400" />
                      <div>
                        <p className="text-sm font-medium text-gray-900">{t.org_name}</p>
                        <p className="text-xs text-gray-400 font-mono">{t.org_id.slice(0, 8)}...</p>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4">
                    <span className="text-xs capitalize text-gray-600">{t.plan}</span>
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={cn(
                        "px-2 py-0.5 rounded-full text-xs font-medium",
                        statusColor[t.status]
                      )}
                    >
                      {t.status}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <div className="flex gap-2">
                      {t.status !== "ACTIVE" && (
                        <button
                          onClick={() => activateMut.mutate(t.org_id)}
                          disabled={activateMut.isPending}
                          className="text-xs bg-green-50 text-green-700 px-3 py-1 rounded-lg hover:bg-green-100 transition-colors"
                        >
                          Активировать
                        </button>
                      )}
                      {t.status === "ACTIVE" && (
                        <button
                          onClick={() => deactivateMut.mutate(t.org_id)}
                          disabled={deactivateMut.isPending}
                          className="text-xs bg-yellow-50 text-yellow-700 px-3 py-1 rounded-lg hover:bg-yellow-100 transition-colors"
                        >
                          Деактивировать
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {tenants.length === 0 && (
            <div className="text-center py-8 text-gray-400 text-sm">Нет тенантов</div>
          )}
        </div>
      )}
    </div>
  );
}
