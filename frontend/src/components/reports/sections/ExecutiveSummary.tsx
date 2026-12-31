import { useTranslation } from 'react-i18next';
import React from 'react';
import { TrendingUp, Package, AlertTriangle } from 'lucide-react';
import { SectionHeader } from '../shared/SectionHeader';
import { useCurrency } from '@/contexts/CurrencyContext';

interface Props {
  healthyPct: number;
  totalSavings: number;
  issuesCount: number;
  criticalCount: number;
}

export function ExecutiveSummary({ healthyPct, totalSavings, issuesCount, criticalCount }: Props) {
  const { t } = useTranslation('reports');
  const { formatCurrency } = useCurrency();

  return (
    <section aria-label={t('executive.title')}>
      <SectionHeader
        title={t('executive.title')}
        subtitle={t('executive.subtitle')}
        icon={<TrendingUp className="w-4 h-4" />}
      />
      <div className="neu-card rounded-2xl p-5">
        <div className="grid grid-cols-3 gap-3 sm:gap-4 mb-4">
          <div className="text-center p-3 sm:p-4 rounded-xl bg-emerald-50 dark:bg-emerald-500/5 border border-emerald-200/50 dark:border-emerald-500/20">
            <TrendingUp className="w-6 h-6 sm:w-8 sm:h-8 text-emerald-600 dark:text-emerald-400 mx-auto mb-1.5" />
            <p className="text-base sm:text-3xl font-bold break-words text-emerald-700 dark:text-emerald-400">{healthyPct}%</p>
            <p className="text-xs sm:text-xs text-muted-foreground mt-0.5">{t('overview.health')}</p>
          </div>
          <div className="text-center p-3 sm:p-4 rounded-xl bg-blue-50 dark:bg-blue-500/5 border border-blue-200/50 dark:border-blue-500/20">
            <Package className="w-6 h-6 sm:w-8 sm:h-8 text-blue-600 dark:text-blue-400 mx-auto mb-1.5" />
            <p className="text-base sm:text-3xl font-bold break-words text-blue-700 dark:text-blue-400">{formatCurrency(totalSavings)}</p>
            <p className="text-xs sm:text-xs text-muted-foreground mt-0.5">{t('executive.savings')}</p>
          </div>
          <div className="text-center p-3 sm:p-4 rounded-xl bg-rose-50 dark:bg-rose-500/5 border border-rose-200/50 dark:border-rose-500/20">
            <AlertTriangle className="w-6 h-6 sm:w-8 sm:h-8 text-rose-600 dark:text-rose-400 mx-auto mb-1.5" />
            <p className="text-base sm:text-3xl font-bold break-words text-rose-700 dark:text-rose-400">{issuesCount}</p>
            <p className="text-xs sm:text-xs text-muted-foreground mt-0.5">{t('overview.issues')}</p>
          </div>
        </div>
        <div className="rounded-xl bg-slate-50 dark:bg-slate-800/50 p-4">
          <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
            <span className="font-semibold">{t('executive.summary')}</span>{' '}
            {healthyPct >= 80
              ? `${t('executive.strong', { pct: healthyPct })} `
              : `${t('executive.attention', { pct: healthyPct })} `}
            {totalSavings > 0
              ? `${t('executive.couldSave', { amount: formatCurrency(totalSavings) })} `
              : `${t('executive.noSavings')} `}
            {criticalCount > 0
              ? t('executive.critical', { n: criticalCount })
              : issuesCount > 0
              ? t('executive.review', { n: issuesCount })
              : t('executive.normal')}
          </p>
        </div>
      </div>
    </section>
  );
}
