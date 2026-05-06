import { FileText } from "lucide-react";
import type { QuerySource } from "@/types/models";

export function SourceCard({ source }: { source: QuerySource }) {
  return (
    <div className="flex items-center gap-2 bg-gray-50 border border-gray-200 rounded-lg px-3 py-2 text-xs text-gray-600">
      <FileText size={12} className="text-gray-400 flex-shrink-0" />
      <span className="truncate max-w-[180px]">{source.filename}</span>
      <span className="text-gray-400 flex-shrink-0">стр. {source.page}</span>
      <span className="text-blue-500 flex-shrink-0 ml-auto">{(source.score * 100).toFixed(0)}%</span>
    </div>
  );
}
