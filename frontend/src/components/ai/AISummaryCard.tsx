import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles, Loader2, RefreshCw } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ragQuery } from '@/lib/knowledgeApi';
import { FormattedMessage } from './FormattedMessage';
import { useTranslation } from 'react-i18next';
import { cn } from '@/lib/utils';
import { useAuthContext } from '@/contexts/AuthContext';

type Props = {
  title?: string;
  question: string;
  productId?: string;
  sourceType?: string;
  className?: string;
};

export function AISummaryCard({
  title = 'AI Summary',
  question,
  productId,
  sourceType,
  className,
}: Props) {
  const { t, i18n } = useTranslation();
  const { userRole } = useAuthContext();
  
  const [summary, setSummary] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [grounded, setGrounded] = useState(false);
  const [lastGenerated, setLastGenerated] = useState<string | null>(null);
  const [hasCachedValue, setHasCachedValue] = useState(false);

  // Compute a unique cache key based on configuration
  const cacheKey = `ai_summary:${sourceType || 'general'}:${productId || 'all'}:${question}`;

  useEffect(() => {
    try {
      const cached = localStorage.getItem(cacheKey);
      if (cached) {
        const parsed = JSON.parse(cached);
        setSummary(parsed.answer);
        setGrounded(Boolean(parsed.grounded));
        setLastGenerated(parsed.timestamp || null);
        setHasCachedValue(true);
      } else {
        setSummary(null);
        setGrounded(false);
        setLastGenerated(null);
        setHasCachedValue(false);
      }
    } catch (e) {
      console.error('Error reading AI Summary from cache:', e);
      setSummary(null);
      setGrounded(false);
      setLastGenerated(null);
      setHasCachedValue(false);
    }
  }, [cacheKey]);

  const handleGenerate = async () => {
    setLoading(true);
    try {
      const res = await ragQuery({
        question,
        product_id: productId,
        source_type: sourceType,
      });
      const timestamp = new Date().toISOString();
      const cacheData = {
        answer: res.answer,
        grounded: Boolean(res.grounded),
        timestamp,
      };
      
      localStorage.setItem(cacheKey, JSON.stringify(cacheData));
      setSummary(res.answer);
      setGrounded(Boolean(res.grounded));
      setLastGenerated(timestamp);
      setHasCachedValue(true);
    } catch (err) {
      console.error(err);
      // Fallback message, but do not cache it in localStorage so the user can retry
      setSummary('AI summary will appear after knowledge is indexed. Run forecasts or generate insights.');
      setGrounded(false);
      setLastGenerated(null);
      setHasCachedValue(true); // set true in-memory to display the error, but localStorage remains clean
    } finally {
      setLoading(false);
    }
  };

  const formattedTime = lastGenerated
    ? new Date(lastGenerated).toLocaleString(i18n.language, {
        dateStyle: 'short',
        timeStyle: 'short',
      })
    : '';

  // Generating a summary needs the use_copilot permission, which viewers lack.
  if (userRole === 'viewer') return null;

  return (
    <div className={cn("neu-panel rounded-3xl p-6", className)}>
      <div className="flex items-center gap-2 mb-4 pb-4 border-b border-border/40">
        <motion.div 
          className="w-8 h-8 rounded-xl neu-panel-inset flex items-center justify-center"
          whileHover={{ scale: 1.15, rotate: 10 }}
          whileTap={{ scale: 0.95 }}
          transition={{ type: 'spring', stiffness: 400, damping: 20 }}
        >
          <Sparkles className="w-4 h-4 text-primary" />
        </motion.div>
        <h3 className="text-lg font-bold text-foreground flex items-center gap-2">
          {title}
          {grounded && (
            <span className="text-xs font-semibold text-primary/80 bg-primary/10 px-2 py-0.5 rounded-md">Grounded</span>
          )}
        </h3>
      </div>
      
      <div className="pt-2">
        {loading ? (
          <div className="flex flex-col gap-4 py-8 px-6 neu-panel-inset rounded-2xl overflow-hidden relative">
            {/* Shimmer effect background */}
            <motion.div 
              className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-primary/5 to-transparent pointer-events-none"
              animate={{ x: ['100%', '-100%'] }}
              transition={{ duration: 1.2, repeat: Infinity, ease: 'linear' }}
            />
            
            <div className="flex items-center gap-3 text-[15px] font-bold text-primary relative z-10">
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 0.6, repeat: Infinity, ease: 'linear' }}
              >
                <Sparkles className="w-5 h-5 drop-shadow-sm" />
              </motion.div>
              Synthesizing Insights...
            </div>
            
            <div className="space-y-3 w-full relative z-10 mt-2">
              <div className="h-3.5 w-full rounded-md bg-primary/20 animate-pulse" style={{ animationDuration: '0.7s' }} />
              <div className="h-3.5 w-[85%] rounded-md bg-primary/15 animate-pulse" style={{ animationDuration: '0.7s', animationDelay: '0.1s' }} />
              <div className="h-3.5 w-[92%] rounded-md bg-primary/10 animate-pulse" style={{ animationDuration: '0.7s', animationDelay: '0.2s' }} />
              <div className="h-3.5 w-[70%] rounded-md bg-primary/5 animate-pulse" style={{ animationDuration: '0.7s', animationDelay: '0.3s' }} />
            </div>
          </div>
        ) : hasCachedValue && summary ? (
          <div className="space-y-6">
            <div className="p-5 rounded-2xl neu-panel-inset">
              <FormattedMessage content={summary} className="text-[15px] leading-relaxed text-foreground" />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-4 text-xs font-medium text-muted-foreground px-2">
              {formattedTime && (
                <span className="opacity-80">
                  {t('ai:lastGenerated')}: {formattedTime}
                </span>
              )}
              <motion.button
                onClick={handleGenerate}
                className="h-9 px-4 rounded-xl neu-panel active:neu-button-active flex items-center gap-2 hover:text-primary transition-all duration-200"
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                <RefreshCw className="w-3.5 h-3.5" />
                {t('ai:regenerate')}
              </motion.button>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center py-10 px-4 text-center space-y-6 neu-panel-inset rounded-2xl">
            <motion.div 
              className="w-16 h-16 rounded-3xl neu-panel flex items-center justify-center text-primary relative"
              whileHover={{ scale: 1.1, rotate: 5 }}
              whileTap={{ scale: 0.95 }}
            >
              <div className="absolute inset-0 rounded-3xl animate-ping opacity-20 bg-primary" />
              <motion.div
                animate={{ rotate: [0, 10, -10, 0] }}
                transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
              >
                <Sparkles className="w-8 h-8" />
              </motion.div>
            </motion.div>
            <div className="max-w-md">
              <p className="text-[15px] font-medium text-muted-foreground leading-relaxed">
                {t('ai:notGenerated')}
              </p>
            </div>
            <motion.button
              onClick={handleGenerate}
              className="group neu-panel active:neu-button-active text-primary font-bold rounded-xl px-6 py-3 flex items-center gap-2 transition-all duration-300"
              whileHover={{ scale: 1.05, y: -2 }}
              whileTap={{ scale: 0.95 }}
            >
              <motion.div
                whileHover={{ rotate: 12, scale: 1.2 }}
                transition={{ type: 'spring', stiffness: 400, damping: 20 }}
              >
                <Sparkles className="w-4 h-4" />
              </motion.div>
              {t('ai:generate')}
            </motion.button>
          </div>
        )}
      </div>
    </div>
  );
}
