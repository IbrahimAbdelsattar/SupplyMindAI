import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { motion } from 'framer-motion';
import { DashboardSidebar } from '@/components/dashboard/DashboardSidebar';
import { DashboardHeader } from '@/components/dashboard/DashboardHeader';
import { AISummaryCard } from '@/components/ai/AISummaryCard';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Brain,
  Lightbulb,
  ArrowUp,
  ArrowDown,
  Minus,
  Sparkles,
  AlertTriangle,
  Shield,
  Zap,
  Loader2,
} from 'lucide-react';

import { cn } from '@/lib/utils';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '@/lib/api';
import { useAiAnalysis } from '@/hooks/useAiAnalysis';
import { Button } from '@/components/ui/button';
import { useAuthContext } from '@/contexts/AuthContext';

type Product = { product_id: string; product_name: string };

type InsightItem = {
  title: string;
  description: string;
  impact: string;
  direction: string;
  factor: string;
  /** The figure the insight rests on. */
  evidence?: string;
};

type InsightsResponse = {
  insights: InsightItem[];
  executive_summary: string;
  recommendations: string[];
};


const FACTORS = ['demand', 'stock', 'seasonality', 'variability', 'supplier', 'model'];

/* ── Single Key Insight Card ── */
function InsightCard({
  insight,
  index,
}: {
  insight: InsightItem;
  index: number;
}) {
  const { t } = useTranslation();

  const isUp = insight.direction === 'up';
  const isDown = insight.direction === 'down';
  const isHigh = insight.impact === 'high';
  const isMedium = insight.impact === 'medium';

  const impactConfig = {
    high: {
      bg: 'bg-destructive/10',
      text: 'text-destructive',
      border: 'border-destructive/20',
      icon: AlertTriangle,
    },
    medium: {
      bg: 'bg-warning/10',
      text: 'text-warning',
      border: 'border-warning/20',
      icon: Zap,
    },
    low: {
      bg: 'bg-muted',
      text: 'text-muted-foreground',
      border: 'border-border',
      icon: Shield,
    },
  } as const;

  const impact = impactConfig[insight.impact as keyof typeof impactConfig] ?? impactConfig.low;
  const ImpactIcon = impact.icon;

  const directionConfig = isUp
    ? { bg: 'bg-success/10', text: 'text-success', Icon: ArrowUp }
    : isDown
    ? { bg: 'bg-destructive/10', text: 'text-destructive', Icon: ArrowDown }
    : { bg: 'bg-muted', text: 'text-muted-foreground', Icon: Minus };

  const DirIcon = directionConfig.Icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: index * 0.05 }}
      className={cn(
        'rounded-2xl border bg-card overflow-hidden',
        isHigh ? 'border-destructive/20' : isMedium ? 'border-warning/15' : 'border-border'
      )}
    >
      {/* Coloured top accent bar */}
      <div
        className={cn(
          'h-1 w-full',
          isHigh ? 'bg-destructive' : isMedium ? 'bg-warning' : 'bg-muted-foreground/30'
        )}
      />

      <div className="p-4 sm:p-5">
        {/* Header row */}
        <div className="flex items-start gap-3 sm:gap-4">
          {/* Direction badge */}
          <div
            className={cn(
              'w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0',
              directionConfig.bg
            )}
          >
            <DirIcon className={cn('w-5 h-5', directionConfig.text)} />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2 mb-2">
              <h4 className="font-semibold text-sm sm:text-base leading-snug">{insight.title}</h4>

              {/* Badges */}
              <div className="flex items-center gap-2 flex-shrink-0">
                <span
                  className={cn(
                    'inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[10px] sm:text-xs font-semibold border',
                    impact.bg,
                    impact.text,
                    impact.border
                  )}
                >
                  <ImpactIcon className="w-3 h-3" />
                  {t(`insights:impact.${insight.impact}`, insight.impact)}
                </span>
              </div>
            </div>

            <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed">
              {insight.description}
            </p>
          </div>
        </div>

        {(insight.evidence || insight.factor) && (
          <div className="mt-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pt-3 border-t border-border">
            {insight.evidence && (
              <p className="text-xs text-foreground">
                <span className="text-muted-foreground">{t('insights:insights.evidence')} </span>
                <bdi>{insight.evidence}</bdi>
              </p>
            )}
            {insight.factor && (
              <span className="self-start flex-shrink-0 px-2.5 py-1 text-xs rounded-full bg-primary/10 text-primary font-medium border border-primary/20">
                {FACTORS.includes(insight.factor) ? t(`insights:factor.${insight.factor}`) : insight.factor}
              </span>
            )}
          </div>
        )}
      </div>
    </motion.div>
  );
}

/* ════════════════════════════════════════════════
   Main Page
════════════════════════════════════════════════ */
const AIInsights = () => {
  const { t, i18n } = useTranslation();
  const { userRole } = useAuthContext();
  const isViewer = userRole === 'viewer';
  const [selectedProduct, setSelectedProduct] = useState('');

  const { data: products } = useQuery({
    queryKey: ['products'],
    queryFn: () => apiFetch<Product[]>('/data/products'),
  });

  const productId = selectedProduct || products?.[0]?.product_id || 'BL_KIT';

  const payload = useMemo(() => ({ product_id: productId }), [productId]);
  const { result, elapsedMs, status, preview, error, isStreaming, start } = useAiAnalysis<InsightsResponse>({
    endpoint: '/insights/generate/stream',
    payload,
    cacheKey: `ai-insights-v2-${i18n.language}-${productId}`,
    previewField: 'executive_summary',
  });

  const insights = result?.insights ?? [];
  const summary = result?.executive_summary;
  const recommendations = result?.recommendations ?? [];

  /* ─── Insight summary stats ─── */
  const highCount = insights.filter((i) => i.impact === 'high').length;
  const mediumCount = insights.filter((i) => i.impact === 'medium').length;
  const lowCount = insights.filter((i) => i.impact === 'low').length;

  return (
    <div className="flex min-h-screen bg-background">
      <DashboardSidebar />

      <div className="flex-1 flex flex-col min-w-0">
        <DashboardHeader title={t('insights:title')} subtitle={t('insights:subtitle')} />

        <main className="flex-1 p-3 pb-24 sm:p-6 sm:pb-24 space-y-5 sm:space-y-6 overflow-y-auto">
          {/* ── Cached AI Summary Card ── */}
          {productId && (
            <AISummaryCard
              title={t('insights:summaryCard.title')}
              productId={productId}
              sourceType="insight"
              question={t('insights:summaryCard.question', { productId })}
            />
          )}

          {/* ── Product selector + generate button ── */}
          <div className="flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
            <Select value={productId} onValueChange={setSelectedProduct}>
              <SelectTrigger className="w-full sm:w-64">
                <SelectValue placeholder={t('insights:product.select')} />
              </SelectTrigger>
              <SelectContent>
                {(products ?? []).map((p) => (
                  <SelectItem key={p.product_id} value={p.product_id}>
                    {p.product_name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {!isViewer && (
              <Button
                onClick={() => void start()}
                disabled={isStreaming}
                className="flex items-center gap-2"
              >
                <Sparkles className="w-4 h-4" />
                {isStreaming ? t('insights:actions.generating') : t('insights:actions.generate')}
              </Button>
            )}
          </div>

          {/* ── Executive Summary ── */}
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
            <Card className="border-primary/30 bg-primary/[0.02] overflow-hidden relative">
              <CardContent className="pt-5 sm:pt-6">
                <div className="flex items-start gap-3 sm:gap-4">
                  <div className="w-10 h-10 sm:w-12 sm:h-12 rounded-xl bg-primary/10 flex items-center justify-center flex-shrink-0">
                    <Brain className="w-5 h-5 sm:w-6 sm:h-6 text-primary" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="text-base sm:text-lg font-semibold mb-2">{t('insights:summary.title')}</h3>

                    {/* Streaming status indicator */}
                    {isStreaming && (
                      <div className="flex items-center gap-2 mb-3 px-3 py-2 rounded-lg bg-primary/5 border border-primary/10">
                        <Loader2 className="w-4 h-4 text-primary animate-spin" />
                        <span className="text-xs text-primary font-medium">{status}</span>
                      </div>
                    )}

                    {/* Error display */}
                    {error && (
                      <div role="alert" className="mb-3 p-3 rounded-lg bg-destructive/10 border border-destructive/20">
                        <p className="text-xs text-destructive">{error}</p>
                      </div>
                    )}

                    <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed">
                      {summary || preview || (!isStreaming && t('insights:summary.placeholder'))}
                    </p>

                    {/* Elapsed time badge */}
                    {elapsedMs != null && (
                      <span className="inline-block mt-2 px-2 py-0.5 text-[10px] font-medium text-muted-foreground bg-muted rounded-full">
                        {t('ai:elapsed', { seconds: (elapsedMs / 1000).toFixed(1) })}
                      </span>
                    )}

                    {/* Recommendations grid */}
                    {recommendations.length > 0 && (
                      <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {recommendations.map((rec, i) => (
                          <motion.div
                            key={rec}
                            initial={{ opacity: 0, x: -10 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ delay: 0.1 + i * 0.06 }}
                            className="flex items-start gap-2 bg-primary/5 rounded-lg px-3 py-2 border border-primary/10"
                          >
                            <span className="w-5 h-5 rounded-full bg-primary/15 text-primary text-[10px] font-bold flex items-center justify-center flex-shrink-0 mt-0.5">
                              {i + 1}
                            </span>
                            <p className="text-xs text-muted-foreground leading-relaxed">{rec}</p>
                          </motion.div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          </motion.div>


          {/* ── Key Insights (power section) ── */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.2 }}
          >
            <Card>
              <CardHeader className="pb-3 sm:pb-5">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 mb-0.5">
                      <Lightbulb className="w-4 h-4 text-primary" />
                      <CardTitle className="text-base sm:text-lg">{t('insights:insights.title')}</CardTitle>
                    </div>
                    <CardDescription className="text-xs sm:text-sm">
                      {t('insights:insights.description')}
                    </CardDescription>
                  </div>

                  {/* Stats bar — visible when there are insights */}
                  {insights.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2">
                      {highCount > 0 && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-destructive/10 text-destructive border border-destructive/20">
                          <AlertTriangle className="w-3 h-3" />
                          {highCount} {t('insights:impact.high')}
                        </span>
                      )}
                      {mediumCount > 0 && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-warning/10 text-warning border border-warning/20">
                          <Zap className="w-3 h-3" />
                          {mediumCount} {t('insights:impact.medium')}
                        </span>
                      )}
                      {lowCount > 0 && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-muted text-muted-foreground">
                          <Shield className="w-3 h-3" />
                          {lowCount} {t('insights:impact.low')}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </CardHeader>

              <CardContent className="space-y-3 sm:space-y-4">
                {insights.length === 0 && !isStreaming && (
                  <div className="flex flex-col items-center justify-center py-14 gap-4 text-center">
                    <div className="w-14 h-14 rounded-2xl bg-muted flex items-center justify-center">
                      <Lightbulb className="w-7 h-7 text-muted-foreground" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-foreground mb-1">{t('ai:noInsights')}</p>
                      <p className="text-xs text-muted-foreground max-w-xs">
                        {t('insights:insights.empty')}
                      </p>
                    </div>
                  </div>
                )}

                {isStreaming && !result && (
                  <div className="flex flex-col items-center justify-center py-14 gap-4">
                    <div className="w-12 h-12 rounded-2xl bg-primary/10 flex items-center justify-center animate-pulse">
                      <Brain className="w-6 h-6 text-primary" />
                    </div>
                    <p className="text-sm text-muted-foreground">{t('insights:actions.generating')}</p>
                  </div>
                )}

                {insights.map((insight, index) => (
                  <InsightCard key={`${insight.title}-${index}`} insight={insight} index={index} />
                ))}
              </CardContent>
            </Card>
          </motion.div>


        </main>
      </div>
    </div>
  );
};

export default AIInsights;
