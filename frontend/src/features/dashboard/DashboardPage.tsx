import { useQuery } from "@tanstack/react-query";
import { Database, FileText, MessageSquare, Activity } from "lucide-react";
import api from "@/lib/axios";
import { useAuthStore } from "@/features/auth/auth.store";

interface Stats {
  kb_count: number;
  doc_count: number;
  query_count: number;
  tenant_status: string;
}

export function DashboardPage() {
  const { user } = useAuthStore();

  const { data: stats } = useQuery<Stats>({
    queryKey: ["dashboard-stats"],
    queryFn: async () => {
      const [kbs, qh] = await Promise.all([
        api.get("/collections/"),
        api.get("/query/history?limit=5"),
      ]);
      const totalDocs = (kbs.data as { doc_count: number }[]).reduce(
        (sum: number, kb: { doc_count: number }) => sum + kb.doc_count,
        0
      );
      return {
        kb_count: kbs.data.length,
        doc_count: totalDocs,
        query_count: qh.data.length,
        tenant_status: "ACTIVE",
      };
    },
  });

  const cards = [
    { label: "Базы знаний", value: stats?.kb_count ?? 0, icon: Database, color: "text-blue-600" },
    { label: "Документов", value: stats?.doc_count ?? 0, icon: FileText, color: "text-green-600" },
    { label: "Запросов (последние)", value: stats?.query_count ?? 0, icon: MessageSquare, color: "text-purple-600" },
    { label: "Статус тенанта", value: stats?.tenant_status ?? "—", icon: Activity, color: "text-orange-600" },
  ];

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 mt-1">
          Добро пожаловать, {user?.full_name ?? user?.email}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6">
        {cards.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm text-gray-500">{label}</span>
              <Icon size={20} className={color} />
            </div>
            <p className="text-3xl font-bold text-gray-900">{value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
