import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  CheckCircle2,
  Cpu,
  Database,
  Globe,
  Loader2,
  RefreshCw,
  Server,
} from 'lucide-react';
import { api } from '../services/api';
import { ErrorBanner, PageHeader } from '../components/ui';

export function AdminHealthPage() {
  const healthQuery = useQuery({
    queryKey: ['admin', 'health'],
    queryFn: api.getAdminHealth,
  });

  const health = healthQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Health & Diagnostics"
        subtitle="Live health report across database connectivity, AI inference provider, and open-data taxonomy feed."
        actions={
          <button
            type="button"
            disabled={healthQuery.isFetching}
            onClick={() => healthQuery.refetch()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${healthQuery.isFetching ? 'animate-spin' : ''}`} />
            Refresh Diagnostics
          </button>
        }
      />

      <ErrorBanner error={healthQuery.error} />

      {healthQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Querying system health...
        </div>
      ) : (
        health && (
          <div className="space-y-6">
            <div className="flex items-center gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 dark:border-emerald-900/70 dark:bg-emerald-950/40">
              <CheckCircle2 className="h-6 w-6 text-emerald-600 dark:text-emerald-400" />
              <div>
                <p className="font-display text-base font-bold text-emerald-900 dark:text-emerald-200">
                  {health.app} v{health.version} — Status: {health.status.toUpperCase()}
                </p>
                <p className="text-xs text-emerald-700 dark:text-emerald-300">
                  Core API services and persistence layers are responding normally.
                </p>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Server className="h-4 w-4 text-indigo-500" />
                  Database
                </div>
                <p className="mt-2 font-mono text-sm font-bold text-slate-900 dark:text-white">
                  {health.database}
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Cpu className="h-4 w-4 text-emerald-500" />
                  AI Provider
                </div>
                <p className="mt-2 font-mono text-sm font-bold text-slate-900 dark:text-white">
                  {health.ai_provider}
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Globe className="h-4 w-4 text-amber-500" />
                  Open Data Provider
                </div>
                <p className="mt-2 font-mono text-sm font-bold text-slate-900 dark:text-white">
                  {health.open_data_provider}
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Database className="h-4 w-4 text-indigo-500" />
                  Active Profiles
                </div>
                <p className="tabular-nums mt-2 font-mono text-sm font-bold text-slate-900 dark:text-white">
                  {health.active_scoring_profiles}
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Platform Entity Totals
                </h2>
              </div>
              <dl className="mt-4 grid gap-4 sm:grid-cols-3">
                <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">Registered Users</dt>
                  <dd className="font-display tabular-nums mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                    {health.total_users}
                  </dd>
                </div>
                <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">Uploaded Resumes</dt>
                  <dd className="font-display tabular-nums mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                    {health.total_resumes}
                  </dd>
                </div>
                <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">Total Analyses</dt>
                  <dd className="font-display tabular-nums mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                    {health.total_analyses}
                  </dd>
                </div>
              </dl>
            </div>
          </div>
        )
      )}
    </div>
  );
}
