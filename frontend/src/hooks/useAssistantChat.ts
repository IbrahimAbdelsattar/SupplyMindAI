import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { consumeSSE } from '@/lib/stream';

export interface ChatSource {
  document_id: string;
  title: string;
}

export interface ChatMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  sources?: ChatSource[];
  streaming?: boolean;
}

interface ChatResult {
  answer?: string;
  session_id?: string;
  sources?: ChatSource[];
}

/** A conversation with one assistant; it keeps its session until the component goes away. */
export function useAssistantChat(mode: 'support' | 'business') {
  const { t } = useTranslation();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  /** What the assistant is doing, until its first words arrive. */
  const [waiting, setWaiting] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const sessionRef = useRef<string>();
  const nextId = useRef(1);
  const controllerRef = useRef<AbortController | null>(null);

  /** Ends the running answer; what has been written so far stays. */
  const stop = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setWaiting(null);
    setBusy(false);
    setMessages((all) => all.map((message) => (message.streaming ? { ...message, streaming: false } : message)));
  }, []);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const send = useCallback(
    async (question: string, productId?: string) => {
      const controller = new AbortController();
      controllerRef.current = controller;
      const current = () => !controller.signal.aborted;
      const questionId = nextId.current++;
      const answerId = nextId.current++;
      const showAnswer = (update: (previous: ChatMessage) => Partial<ChatMessage>) =>
        setMessages((all) => {
          const previous = all.find((message) => message.id === answerId) ?? {
            id: answerId, role: 'assistant' as const, content: '',
          };
          return [...all.filter((message) => message.id !== answerId), { ...previous, ...update(previous) }];
        });

      setMessages((all) => [...all, { id: questionId, role: 'user', content: question }]);
      setWaiting(t('chatbot:thinking'));
      setBusy(true);

      let answered = false;
      let errorShown = false;
      const outcome = await consumeSSE<ChatResult>('/copilot/chat/stream', {
        body: JSON.stringify({ message: question, session_id: sessionRef.current, product_id: productId, mode }),
        signal: controller.signal,
        callbacks: {
          onStatus: (code, message) => current() && setWaiting(t(`ai:status.${code}`, message)),
          onToken: (text) => {
            if (!current()) return;
            answered = true;
            setWaiting(null);
            showAnswer((previous) => ({ content: previous.content + text, streaming: true }));
          },
          onError: (code) => {
            if (!current()) return;
            errorShown = true;
            showAnswer((previous) => ({
              content: [previous.content, t(`ai:errors.${code}`)].filter(Boolean).join('\n\n'),
              streaming: false,
            }));
          },
        },
      });
      if (!current()) return;

      const result = outcome.result;
      if (result?.session_id) sessionRef.current = result.session_id;
      if (result?.answer) {
        // The final text replaces the streamed one: it has passed the output checks.
        showAnswer(() => ({ content: result.answer, sources: result.sources, streaming: false }));
      } else if (answered) {
        showAnswer(() => ({ streaming: false }));
      } else if (!errorShown) {
        showAnswer(() => ({ content: t('ai:errors.failed') }));
      }
      setWaiting(null);
      setBusy(false);
    },
    [mode, t],
  );

  return { messages, waiting, busy, send, stop };
}
