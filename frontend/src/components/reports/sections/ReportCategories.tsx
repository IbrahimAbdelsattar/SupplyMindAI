import React from 'react';
import { Layers } from 'lucide-react';
import { SectionHeader } from '../shared/SectionHeader';
import { TYPE_COLORS, formatFileSize } from '../data/useReports';
import { formatDate } from '@/lib/dateFormat';
import type { ReportCategory } from '../data/types';

interface Props {
  categories: ReportCategory[];
}

export function ReportCategories({ categories }: Props) {
  if (categories.length === 0) return null;

  return (
    <section aria-label="Report categories">
      <SectionHeader
        title="Report Categories"
        subtitle="Breakdown by report type"
        icon={<Layers className="w-4 h-4" />}
      />
      <div className="neu-card rounded-2xl p-5">
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {categories.map((cat) => (
            <button
              key={cat.key}
              className="text-start rounded-xl border border-slate-200/80 dark:border-slate-800 p-3 hover:border-blue-400/50 dark:hover:border-blue-500/30 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/50"
              aria-label={`${cat.label}: ${cat.count} reports`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-xs font-medium text-slate-700 dark:text-slate-300 truncate max-w-[120px]">
                  {cat.label}
                </span>
                <span
                  className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-xs font-bold ${TYPE_COLORS[cat.key] || TYPE_COLORS.custom}`}
                >
                  {cat.count}
                </span>
              </div>
              <p className="text-xs text-muted-foreground truncate">
                {cat.totalSize > 0 ? formatFileSize(cat.totalSize) : 'No data'}
              </p>
              {cat.lastGenerated && (
                <p className="text-xs text-muted-foreground mt-0.5">
                  Last: {formatDate(cat.lastGenerated)}
                </p>
              )}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
