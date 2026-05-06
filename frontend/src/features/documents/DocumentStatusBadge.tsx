import { cn } from "@/lib/utils";
import type { Document } from "@/types/models";

const config: Record<
  Document["status"],
  { label: string; className: string }
> = {
  pending: { label: "В очереди", className: "bg-gray-100 text-gray-600" },
  processing: { label: "Обработка...", className: "bg-blue-100 text-blue-700 animate-pulse" },
  completed: { label: "Готово", className: "bg-green-100 text-green-700" },
  failed: { label: "Ошибка", className: "bg-red-100 text-red-700" },
};

export function DocumentStatusBadge({ status }: { status: Document["status"] }) {
  const { label, className } = config[status] ?? config.pending;
  return (
    <span className={cn("px-2 py-0.5 rounded-full text-xs font-medium", className)}>
      {label}
    </span>
  );
}
