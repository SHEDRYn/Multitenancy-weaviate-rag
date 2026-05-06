import { useState, useRef, useEffect, useCallback } from "react";
import { useParams } from "react-router-dom";
import { Send, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { streamQuery } from "./chat.api";
import { SourceCard } from "./SourceCard";
import type { QuerySource } from "@/types/models";

interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: QuerySource[];
  isStreaming?: boolean;
}

export function ChatPage() {
  const { id: kbId } = useParams<{ id: string }>();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = useCallback(async () => {
    const question = input.trim();
    if (!question || isLoading || !kbId) return;

    setInput("");
    setIsLoading(true);

    // Добавить сообщение пользователя
    setMessages((prev) => [...prev, { role: "user", content: question }]);

    // Добавить placeholder для ответа ассистента
    setMessages((prev) => [
      ...prev,
      { role: "assistant", content: "", isStreaming: true },
    ]);

    abortRef.current = new AbortController();

    try {
      await streamQuery(
        kbId,
        question,
        (chunk) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.role === "assistant") {
              updated[updated.length - 1] = {
                ...last,
                content: last.content + chunk,
              };
            }
            return updated;
          });
        },
        (sources) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.role === "assistant") {
              updated[updated.length - 1] = {
                ...last,
                sources,
                isStreaming: false,
              };
            }
            return updated;
          });
        },
        (err) => {
          toast.error("Ошибка получения ответа");
          console.error(err);
        },
        abortRef.current.signal,
      );
    } catch {
      // AbortError — пользователь отменил, это нормально
    } finally {
      setIsLoading(false);
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last?.isStreaming) {
          updated[updated.length - 1] = { ...last, isStreaming: false };
        }
        return updated;
      });
    }
  }, [input, isLoading, kbId]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Область сообщений */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 && (
          <div className="text-center py-20 text-gray-400">
            <p className="text-lg font-medium mb-2">Задайте вопрос по базе знаний</p>
            <p className="text-sm">Ответ будет сформирован на основе загруженных документов</p>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-2xl ${msg.role === "user" ? "order-2" : "order-1"}`}>
              {/* Bubble */}
              <div
                className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-blue-600 text-white ml-12"
                    : "bg-white border border-gray-200 text-gray-800 mr-12"
                }`}
              >
                {msg.content || (msg.isStreaming && (
                  <span className="flex items-center gap-2 text-gray-400">
                    <Loader2 size={14} className="animate-spin" />
                    Генерирую ответ...
                  </span>
                ))}
                {msg.isStreaming && msg.content && (
                  <span className="inline-block w-1 h-4 bg-blue-500 ml-0.5 animate-pulse" />
                )}
              </div>

              {/* Источники */}
              {msg.sources && msg.sources.length > 0 && (
                <div className="mt-2 mr-12">
                  <p className="text-xs text-gray-400 mb-2">Источники:</p>
                  <div className="flex flex-wrap gap-2">
                    {msg.sources.map((src, si) => (
                      <SourceCard key={si} source={src} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        <div ref={bottomRef} />
      </div>

      {/* Поле ввода */}
      <div className="border-t border-gray-200 bg-white p-4">
        <div className="flex gap-3 max-w-4xl mx-auto">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Задайте вопрос... (Enter для отправки)"
            rows={2}
            disabled={isLoading}
            className="flex-1 px-4 py-3 border border-gray-300 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none disabled:opacity-50"
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || isLoading}
            className="flex items-center justify-center w-12 h-12 self-end bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {isLoading ? (
              <Loader2 size={18} className="animate-spin" />
            ) : (
              <Send size={18} />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
