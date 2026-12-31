import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { LoaderCircle, MessageSquare, Send, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { FormattedMessage } from "@/components/ai/FormattedMessage";
import { useAssistantChat } from "@/hooks/useAssistantChat";
import type { ProductItem } from "./InventoryTable";

interface ChatBotProps {
  focusedItem: ProductItem | null;
}

export default function ChatBot({ focusedItem }: ChatBotProps) {
  const { t } = useTranslation();
  const [input, setInput] = useState("");
  const { messages, waiting, busy, send, stop } = useAssistantChat("business");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Scroll the message list itself: scrollIntoView would also move the page.
    const viewport = scrollRef.current?.closest("[data-radix-scroll-area-viewport]");
    viewport?.scrollTo({ top: viewport.scrollHeight, behavior: waiting ? "smooth" : "auto" });
  }, [messages, waiting]);

  const ask = () => {
    const question = input.trim();
    if (!question || busy) return;
    setInput("");
    void send(question, focusedItem?.product_id);
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border bg-card">
      <div className="flex items-center gap-2 border-b px-4 py-3">
        <MessageSquare className="h-5 w-5 text-primary" />
        <div className="min-w-0">
          <span className="block text-sm font-semibold text-foreground">{t("chatbot:title")}</span>
          <span className="block text-xs text-muted-foreground">
            {focusedItem ? `${t("chatbot:selected")} ${focusedItem.product_name} (${focusedItem.product_id})` : t("chatbot:noSelection")}
          </span>
        </div>
      </div>

      <ScrollArea className="flex-1 px-4 py-3">
        <div className="flex flex-col gap-3">
          {[{ id: 0, role: "assistant" as const, content: t("chatbot:initialGreeting"), sources: undefined }, ...messages].map((message) => (
            <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
              <div className="max-w-[85%]">
                <div
                  dir="auto"
                  className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    message.role === "user"
                      ? "rounded-br-md rtl:rounded-bl-md rtl:rounded-br-none bg-primary text-primary-foreground"
                      : "rounded-bl-md rtl:rounded-br-md rtl:rounded-bl-none bg-muted"
                  }`}
                >
                  {message.role === "user" ? (
                    <p className="whitespace-pre-wrap">{message.content}</p>
                  ) : (
                    <FormattedMessage content={message.content} />
                  )}
                </div>
                {!!message.sources?.length && (
                  <p className="mt-1 px-1 text-xs text-muted-foreground">
                    {t("chatbot:sources")} {[...new Set(message.sources.map((source) => source.title))].slice(0, 3).join(" · ")}
                  </p>
                )}
              </div>
            </div>
          ))}

          {waiting && (
            <div className="flex justify-start">
              <div className="flex items-center gap-2 rounded-2xl rounded-bl-md rtl:rounded-br-md rtl:rounded-bl-none bg-muted px-4 py-3 text-sm">
                <LoaderCircle className="h-4 w-4 animate-spin" />
                {waiting}
              </div>
            </div>
          )}

          <div ref={scrollRef} />
        </div>
      </ScrollArea>

      <div className="flex gap-2 border-t px-4 py-3">
        <Input
          placeholder={focusedItem ? `${t("chatbot:askAbout")} ${focusedItem.product_name}...` : t("chatbot:inputPlaceholder")}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => event.key === "Enter" && !event.nativeEvent.isComposing && ask()}
          className="flex-1"
          maxLength={8000}
        />
        {busy ? (
          <Button size="icon" variant="outline" onClick={stop} aria-label={t("chatbot:stop")}>
            <Square className="h-4 w-4" />
          </Button>
        ) : (
          <Button size="icon" onClick={ask} disabled={!input.trim()} aria-label={t("chatbot:send")}>
            <Send className="h-4 w-4 rtl:-scale-x-100" />
          </Button>
        )}
      </div>
    </div>
  );
}
