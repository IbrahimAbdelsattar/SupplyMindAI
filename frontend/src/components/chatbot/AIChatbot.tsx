import { useState, useRef, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { motion, AnimatePresence } from 'framer-motion';
import { MessageCircle, X, Send, Square, Bot, User, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { cn } from '@/lib/utils';
import { useAssistantChat } from '@/hooks/useAssistantChat';
import { FormattedMessage } from '../ai/FormattedMessage';
import { useAuthContext } from '@/contexts/AuthContext';
import { useLocation } from 'react-router-dom';

/** Blinking cursor shown at the end of a streaming message */
const StreamCursor = () => (
  <motion.span
    animate={{ opacity: [1, 0] }}
    transition={{ duration: 0.6, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
    className="inline-block w-[2px] h-[1em] bg-current align-middle ml-0.5"
  />
);

export const AIChatbot = () => {
  const { t } = useTranslation();
  const { user, userRole } = useAuthContext();
  const location = useLocation();

  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState('');
  const { messages, waiting, busy, send, stop } = useAssistantChat('support');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ block: 'end' });
  }, [messages, waiting, isOpen]);

  const handleSend = () => {
    const question = input.trim();
    if (!question || busy) return;
    setInput('');
    void send(question);
  };

  const close = () => {
    stop();
    setIsOpen(false);
  };

  if (!user || user.mustChangePassword || userRole === 'viewer') return null;

  // Hide the chatbot widget completely on the landing page
  if (location.pathname === '/') return null;

  return (
    <>
      <motion.button
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.3, duration: 0.2 }}
        aria-label={t('chatbot:open')}
        onClick={() => setIsOpen(true)}
        className={cn(
          'fixed bottom-4 right-4 rtl:right-auto rtl:left-4 sm:bottom-6 sm:right-6 rtl:sm:right-auto rtl:sm:left-6 w-12 h-12 sm:w-14 sm:h-14 rounded-full bg-primary text-primary-foreground flex items-center justify-center z-50',
          'shadow-lg active:scale-95 [@media(hover:hover)]:hover:scale-105 transition-transform duration-200',
          isOpen && 'hidden'
        )}
      >
        <MessageCircle className="w-5 h-5 sm:w-6 sm:h-6" />
        <span className="absolute -top-1 -right-1 rtl:right-auto rtl:-left-1 w-4 h-4 rounded-full bg-accent flex items-center justify-center">
          <Sparkles className="w-3 h-3" />
        </span>
      </motion.button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 sm:inset-auto sm:bottom-6 sm:right-6 rtl:sm:right-auto rtl:sm:left-6 sm:w-96 sm:h-[600px] bg-card border-0 sm:border sm:border-border sm:rounded-2xl flex flex-col overflow-hidden z-50"
          >
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-border bg-card">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-primary/10 flex items-center justify-center">
                  <Bot className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <h3 className="font-semibold">{t('chatbot:header.title')}</h3>
                  <p className="text-xs text-muted-foreground">{t('chatbot:header.subtitle')}</p>
                </div>
              </div>
              <Button variant="ghost" size="icon" onClick={close} aria-label={t('chatbot:close')}>
                <X className="w-5 h-5" />
              </Button>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {[{ id: 0, role: 'assistant' as const, content: t('chatbot:welcome'), streaming: false }, ...messages].map((message) => (
                <motion.div
                  key={message.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={cn('flex gap-3', message.role === 'user' && 'flex-row-reverse')}
                >
                  <div
                    className={cn(
                      'w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0',
                      message.role === 'user'
                        ? 'bg-primary text-primary-foreground'
                        : 'bg-accent/10 text-accent'
                    )}
                  >
                    {message.role === 'user' ? (
                      <User className="w-4 h-4" />
                    ) : (
                      <Bot className="w-4 h-4" />
                    )}
                  </div>
                  <div
                    dir="auto"
                    className={cn(
                      'max-w-[80%] p-3 rounded-2xl text-sm',
                      message.role === 'user'
                        ? 'bg-primary text-primary-foreground rounded-tr-sm rtl:rounded-tl-sm rtl:rounded-tr-none'
                        : 'bg-muted rounded-tl-sm rtl:rounded-tr-sm rtl:rounded-tl-none'
                    )}
                  >
                    {message.role === 'user' ? (
                      <p className="whitespace-pre-line">{message.content}</p>
                    ) : (
                      <>
                        <FormattedMessage content={message.content} />
                        {message.streaming && <StreamCursor />}
                      </>
                    )}
                  </div>
                </motion.div>
              ))}

              {/* Thinking dots — shown only before first token */}
              {waiting && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex gap-3">
                  <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center">
                    <Bot className="w-4 h-4 text-accent" />
                  </div>
                  <div className="bg-muted p-3 rounded-2xl rounded-tl-sm rtl:rounded-tr-sm rtl:rounded-tl-none">
                    <span className="text-xs text-muted-foreground block mb-1">
                      {waiting}
                    </span>
                    <div className="flex gap-1">
                      <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: '150ms' }} />
                      <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                  </div>
                </motion.div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Quick questions */}
            {messages.length === 0 && (
              <div className="px-4 pb-2">
                <p className="text-xs text-muted-foreground mb-2">{t('chatbot:quickQuestions')}</p>
                <div className="flex flex-wrap gap-2">
                  {(t('chatbot:quickQuestionsList', { returnObjects: true }) as string[]).map((question) => (
                    <button
                      key={question}
                      onClick={() => void send(question)}
                      className="px-3 py-1.5 text-xs rounded-full border border-border hover:border-primary/50 hover:bg-primary/5 transition-colors"
                    >
                      {question}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Input */}
            <div className="p-4 border-t border-border bg-card safe-area-bottom">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="flex gap-2"
              >
                <Input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={t('chatbot:placeholder')}
                  maxLength={8000}
                  className="flex-1"
                />
                {busy ? (
                  <Button type="button" size="icon" variant="outline" onClick={stop} aria-label={t('chatbot:stop')}>
                    <Square className="w-4 h-4" />
                  </Button>
                ) : (
                  <Button type="submit" size="icon" disabled={!input.trim()} aria-label={t('chatbot:send')}>
                    <Send className="w-4 h-4 rtl:-scale-x-100" />
                  </Button>
                )}
              </form>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
};
