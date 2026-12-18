import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, Filter, History, Loader2, Target, Zap } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, ErrorBanner, PageHeader } from '../components/ui';
import { CareerLevel, ScanType } from '../types/api';
import {
  CAREER_LEVELS,
  formatCareerLevel,
  formatDateTime,
  formatScanType,
  getScoreBadgeClasses,
  getStatusBadgeClasses,
} from '../utils/format';

export function HistoryPage() {
  const [scanType, setScanType] = useState<ScanType | ''>('');
  const [careerLevel, setCareerLevel] = useState<CareerLevel | ''>('');

  const analysesQuery = useQuery({
    queryKey: ['analyses', { scanType, careerLevel }],
    queryFn: () =>
      api.listAnalyses({
        scan_type: scanType,
        career_level: careerLevel,
      }),
  });

  const rows = analysesQuery.data || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analysis History"
        subtitle="Filter past Quick Scans and Deep Scans by mode and target career level."
        actions={
          <>
            <Link
              to="/scan/quick"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Zap className="h-3.5 w-3.5" />
              Quick Scan
            </Link>
            <Link
              to="/scan/deep"
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              <Target className="h-3.5 w-3.5" />
              Deep Scan
            </Link>
          </>
        }
      />

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          <Filter className="h-3.5 w-3.5" />
          Filters
        </div>

        <select
          aria-label="Filter by scan type"
          value={scanType}
          onChange={(e) => setScanType(e.target.value as ScanType | '')}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
        >
          <option value="">All Scan Types</option>
          <option value={ScanType.QUICK_SCAN}>Quick Scan</option>
          <option value={ScanType.DEEP_SCAN}>Deep Scan</option>
        </select>

        <select
          aria-label="Filter by career level"
          value={careerLevel}
          onChange={(e) => setCareerLevel(e.target.value as CareerLevel | '')}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
        >
          <option value="">All Career Levels</option>
          {CAREER_LEVELS.map((lvl) => (
            <option key={lvl.value} value={lvl.value}>
              {lvl.label}
            </option>
          ))}
        </select>

        {(scanType || careerLevel) && (
          <button
            type="button"
            onClick={() => {
              setScanType('');
              setCareerLevel('');
            }}
            className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
          >
            Reset Filters
          </button>
        )}
      </div>

      {analysesQuery.isError && <ErrorBanner error={analysesQuery.error} />}

      {analysesQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading analysis history...
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<History className="h-6 w-6" />}
          title="No matching analyses found"
          description={
            scanType || careerLevel
              ? 'Try clearing your active filters to see all evaluations.'
              : 'Run your first Quick Scan or Deep Scan to start building your evaluation history.'
          }
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                  <th className="px-5 py-3.5">Resume</th>
                  <th className="px-5 py-3.5">Scan Mode</th>
                  <th className="px-5 py-3.5">Career Level</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Overall Score</th>
                  <th className="px-5 py-3.5">Created</th>
                  <th className="px-5 py-3.5 text-right">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {rows.map((item) => (
                  <tr
                    key={item.id}
                    className="transition hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                  >
                    <td className="px-5 py-3.5 font-semibold text-slate-900 dark:text-white">
                      {item.resume_title || 'Resume Document'}
                    </td>
                    <td className="px-5 py-3.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                      {formatScanType(item.scan_type)}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300">
                      {formatCareerLevel(item.career_level)}
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${getStatusBadgeClasses(
                          item.status
                        )}`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`tabular-nums rounded-lg border px-2.5 py-0.5 text-xs font-bold ${getScoreBadgeClasses(
                          item.overall_score
                        )}`}
                      >
                        {item.overall_score !== null && item.overall_score !== undefined
                          ? `${Math.round(item.overall_score)}%`
                          : '—'}
                      </span>
                    </td>
                    <td className="tabular-nums px-5 py-3.5 text-xs text-slate-500 dark:text-slate-400">
                      {formatDateTime(item.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        to={`/analysis/${item.id}`}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-950"
                      >
                        Inspect
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
