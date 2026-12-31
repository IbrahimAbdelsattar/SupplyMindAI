import React from 'react';
import { useTranslation } from 'react-i18next';
import { motion } from 'framer-motion';
import { AlertTriangle, Package, Clock, Check, CheckCircle2, X } from 'lucide-react';
import { timeAgo } from '@/lib/dateFormat';
import { SectionHeader } from '../shared/SectionHeader';
import type { AlertItem, AlertSeverity } from '../data/types';

interface AlertListProps {
  alerts: AlertItem[];
  isLoading: boolean;
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  emptyMessage?: string;
  emptySubtext?: string;
  onAcknowledge?: (alertId: string) => void;
  onDismiss?: (alertId: string) => void;
  onSelect?: (alert: AlertItem) => void;
  isAcknowledging?: boolean;
  isDismissing?: boolean;
}

const SEVERITY_STYLES: Record<AlertSeverity, string> = {
  critical: 'bg-rose-500/10 text-rose-700 dark:text-rose-400 border-rose-200 dark:border-rose-800',
  high: 'bg-orange-500/10 text-orange-700 dark:text-orange-400 border-orange-200 dark:border-orange-800',
  medium: 'bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-200 dark:border-amber-800',
  low: 'bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-800',
};

function getAlertIcon(type: string) {
  return type === 'stockout' || type === 'critical_stock' ? AlertTriangle : Package;
}

function AlertRow({
  alert,
  index,
  onAcknowledge,
  onDismiss,
  onSelect,
}: {
  alert: AlertItem;
  index: number;
  onAcknowledge?: (id: string) => void;
  onDismiss?: (id: string) => void;
  onSelect?: (alert: AlertItem) => void;
}) {
  const { t } = useTranslation();
  const Icon = getAlertIcon(alert.type);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.03 * index, duration: 0.25 }}
      className="group flex items-start gap-3 p-4 rounded-xl border border-slate-100 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors cursor-pointer"
      onClick={() => onSelect?.(alert)}
      role="listitem"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect?.(alert);
        }
      }}
      aria-label={`${alert.title} — ${t(`alerts:severity.${alert.severity}`)}`}
    >
      <div
        className={`flex-shrink-0 w-9 h-9 rounded-xl flex items-center justify-center ${
          alert.severity === 'critical'
            ? 'bg-rose-500/10'
            : alert.severity === 'high'
              ? 'bg-orange-500/10'
              : alert.severity === 'medium'
                ? 'bg-amber-500/10'
                : 'bg-blue-500/10'
        }`}
      >
        <Icon
          className={`w-[18px] h-[18px] ${
            alert.severity === 'critical'
              ? 'text-rose-600 dark:text-rose-400'
              : alert.severity === 'high'
                ? 'text-orange-600 dark:text-orange-400'
                : alert.severity === 'medium'
                  ? 'text-amber-600 dark:text-amber-400'
                  : 'text-blue-600 dark:text-blue-400'
          }`}
          aria-hidden="true"
        />
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <p className="text-sm font-semibold text-foreground truncate">
            <bdi>{alert.title}</bdi>
          </p>
          <span
            className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${SEVERITY_STYLES[alert.severity]}`}
          >
            {t(`alerts:severity.${alert.severity}`)}
          </span>
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
            {t(`alerts:type.${alert.type}`, alert.type)}
          </span>
          {alert.acknowledged && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
              <Check className="w-3 h-3" aria-hidden="true" />
              {t('alerts:acknowledged')}
            </span>
          )}
        </div>

        <p className="text-xs text-muted-foreground mt-1.5 line-clamp-2">
          <bdi>{alert.description}</bdi>
        </p>

        <div className="flex flex-wrap items-center justify-between gap-2 mt-2.5">
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <Package className="w-3 h-3" aria-hidden="true" />
              {alert.product_id}
            </span>
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <Clock className="w-3 h-3" aria-hidden="true" />
              {timeAgo(alert.created_at)}
            </span>
          </div>

          {/* Action buttons — always shown on touch screens and on keyboard focus */}
          <div className="flex items-center gap-1 [@media(hover:hover)]:opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity">
            {!alert.acknowledged && onAcknowledge && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onAcknowledge(alert.id);
                }}
                className="flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/20 transition-colors"
                aria-label={`${t('alerts:acknowledge')} ${alert.title}`}
              >
                <Check className="w-3 h-3" aria-hidden="true" />
                {t('alerts:acknowledge')}
              </button>
            )}
            {onDismiss && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onDismiss(alert.id);
                }}
                className="flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium bg-slate-500/10 text-slate-600 dark:text-slate-400 hover:bg-slate-500/20 transition-colors"
                aria-label={`${t('alerts:dismiss')} ${alert.title}`}
              >
                <X className="w-3 h-3" aria-hidden="true" />
                {t('alerts:dismiss')}
              </button>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
}

export function AlertList({
  alerts,
  isLoading,
  title,
  subtitle,
  icon,
  emptyMessage,
  emptySubtext,
  onAcknowledge,
  onDismiss,
  onSelect,
  isAcknowledging,
  isDismissing,
}: AlertListProps) {
  const { t } = useTranslation();

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: 0.12 }}
      className="neu-card rounded-2xl p-5"
    >
      <SectionHeader
        title={title}
        subtitle={subtitle}
        icon={icon}
        badge={
          alerts.length > 0 ? (
            <span className="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full bg-rose-500/10 text-rose-700 dark:text-rose-400 text-xs font-bold tabular-nums">
              {alerts.length}
            </span>
          ) : undefined
        }
      />

      {isLoading ? (
        <div className="text-center py-8 text-sm text-muted-foreground">
          {t('alerts:loading')}
        </div>
      ) : alerts.length === 0 ? (
        <div className="text-center py-10">
          <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 flex items-center justify-center mx-auto mb-3">
            <CheckCircle2 className="w-6 h-6 text-emerald-500 dark:text-emerald-400" aria-hidden="true" />
          </div>
          <p className="text-sm font-medium text-foreground">
            {emptyMessage ?? t('alerts:noAlerts')}
          </p>
          <p className="text-xs text-muted-foreground mt-1">
            {emptySubtext ?? t('alerts:noAlertsDesc')}
          </p>
        </div>
      ) : (
        <div className="space-y-2" role="list" aria-label={title}>
          {alerts.map((alert, i) => (
            <AlertRow
              key={alert.id}
              alert={alert}
              index={i}
              onAcknowledge={onAcknowledge}
              onDismiss={onDismiss}
              onSelect={onSelect}
            />
          ))}
        </div>
      )}
    </motion.div>
  );
}
