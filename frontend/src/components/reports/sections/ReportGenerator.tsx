import { useTranslation } from 'react-i18next';
import React from 'react';
import { motion } from 'framer-motion';
import { FileText, RefreshCw, BarChart3, ShoppingCart, Building2, Activity, Loader2 } from 'lucide-react';
import { SectionHeader } from '../shared/SectionHeader';
import type { UseMutationResult } from '@tanstack/react-query';

interface Props {
  generateMutation: UseMutationResult<{ status: string; message: string; reports: unknown[] }, Error, void>;
  generateTypeMutation: UseMutationResult<{ status: string; message: string; report: unknown }, Error, string>;
}

const REPORT_TYPES = [
  { key: 'inventory_summary', icon: BarChart3 },
  { key: 'sales_performance', icon: Activity },
  { key: 'abc_analysis', icon: Building2 },
  { key: 'purchase_analysis', icon: ShoppingCart },
  { key: 'operations_overview', icon: FileText },
];

export function ReportGenerator({ generateMutation, generateTypeMutation }: Props) {
  const { t } = useTranslation('reports');

  return (
    <section aria-label={t('generator.title')}>
      <SectionHeader
        title={t('generator.title')}
        subtitle={t('generator.subtitle')}
        icon={<FileText className="w-4 h-4" />}
        action={
          <button
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium rounded-xl bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${generateMutation.isPending ? 'animate-spin' : ''}`} />
            {generateMutation.isPending ? t('generating') : t('generator.generateAll')}
          </button>
        }
      />
      <div className="neu-card rounded-2xl p-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {REPORT_TYPES.map((rt) => {
            const Icon = rt.icon;
            const isGenerating = generateTypeMutation.isPending && generateTypeMutation.variables === rt.key;
            return (
              <div
                key={rt.key}
                className="flex flex-col items-start rounded-xl border border-slate-200/80 dark:border-slate-800 p-4 hover:border-blue-400/50 dark:hover:border-blue-500/30 transition-colors"
              >
                <div className="flex items-center gap-2.5 mb-2">
                  <div className="w-8 h-8 rounded-lg bg-blue-500/10 flex items-center justify-center flex-shrink-0">
                    <Icon className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                  </div>
                  <span className="text-sm font-semibold text-foreground">{t(`types.${rt.key}.label`)}</span>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed mb-3 flex-1">{t(`types.${rt.key}.desc`)}</p>
                <button
                  onClick={() => generateTypeMutation.mutate(rt.key)}
                  disabled={generateTypeMutation.isPending}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                  aria-label={`${t('generator.generate')} ${t(`types.${rt.key}.label`)}`}
                >
                  {isGenerating ? (
                    <Loader2 className="w-3 h-3 animate-spin" />
                  ) : (
                    <RefreshCw className="w-3 h-3" />
                  )}
                  {isGenerating ? t('generating') : t('generator.generate')}
                </button>
              </div>
            );
          })}
        </div>
        {generateMutation.isSuccess && (
          <motion.p
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-3 text-xs text-emerald-600 dark:text-emerald-400 font-medium"
            role="status"
          >
            {t('generator.allDone')}
          </motion.p>
        )}
        {generateTypeMutation.isSuccess && (
          <motion.p
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-3 text-xs text-emerald-600 dark:text-emerald-400 font-medium"
            role="status"
          >
            {t('generator.done')}
          </motion.p>
        )}
        {(generateMutation.isError || generateTypeMutation.isError) && (
          <motion.p
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-3 text-xs text-rose-600 dark:text-rose-400 font-medium"
            role="alert"
          >
            {t('generator.failed')}
          </motion.p>
        )}
      </div>
    </section>
  );
}
