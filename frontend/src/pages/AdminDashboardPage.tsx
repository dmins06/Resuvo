import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  ArrowRight,
  BarChart3,
  Cpu,
  Database,
  FileText,
  Loader2,
  Sliders,
  Users,
} from 'lucide-react';
import { api } from '../services/api';
import { ErrorBanner, PageHeader } from '../components/ui';

export function AdminDashboardPage() {
  const healthQuery = useQuery({
    queryKey: ['admin', 'health'],
    queryFn: api.getAdminHealth,
  });

  const profilesQuery = useQuery({
    queryKey: ['admin', 'scoring-profiles'],
    queryFn: api.listScoringProfiles,
  });

  const sourcesQuery = useQuery({
    queryKey: ['admin', 'data-sources'],
    queryFn: api.listDataSources,
  });

  const health = healthQuery.data;
  const profiles = profilesQuery.data || [];
  const sources = sourcesQuery.data || [];
  const activeProfiles = profiles.filter((p) => p.is_active);
  const provisionalCount = activeProfiles.filter((p) => p.is_provisional).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Administration Overview"
        subtitle="Monitor platform metrics, calibrate career-level scoring profiles, and manage open-data providers."
      />

      {(healthQuery.isError || profilesQuery.isError || sourcesQuery.isError) && (
        <ErrorBanner
          error={healthQuery.error || profilesQuery.error || sourcesQuery.error}
        />
      )}

      {healthQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading system overview...
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Total Users
                </span>
                <Users className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="font-display tabular-nums mt-3 text-3xl font-bold text-slate-900 dark:text-white">
                {health?.total_users ?? '—'}
              </p>
              <Link
                to="/admin/users"
                className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Manage users <ArrowRight className="h-3 w-3" />
              </Link>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Total Resumes
                </span>
                <FileText className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="font-display tabular-nums mt-3 text-3xl font-bold text-slate-900 dark:text-white">
                {health?.total_resumes ?? '—'}
              </p>
              <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                Stored across candidate accounts
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Total Analyses
                </span>
                <BarChart3 className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="font-display tabular-nums mt-3 text-3xl font-bold text-slate-900 dark:text-white">
                {health?.total_analyses ?? '—'}
              </p>
              <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                Quick &amp; Deep Scans executed
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Active Scoring Profiles
                </span>
                <Sliders className="h-4 w-4 text-amber-500" />
              </div>
              <p className="font-display tabular-nums mt-3 text-3xl font-bold text-slate-900 dark:text-white">
                {health?.active_scoring_profiles ?? activeProfiles.length}
              </p>
              <Link
                to="/admin/scoring-profiles"
                className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                {provisionalCount > 0
                  ? `${provisionalCount} provisional profile(s)`
                  : 'Calibrate weights'}{' '}
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Cpu className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                  <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                    Runtime &amp; Provider Stack
                  </h2>
                </div>
                <Link
                  to="/admin/health"
                  className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  Full Diagnostics
                </Link>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-4 text-sm">
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">System Status</dt>
                  <dd className="mt-1 font-semibold uppercase text-emerald-600 dark:text-emerald-400">
                    {health?.status || '—'}
                  </dd>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">Database</dt>
                  <dd className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                    {health?.database || '—'}
                  </dd>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">AI Provider</dt>
                  <dd className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                    {health?.ai_provider || '—'}
                  </dd>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500 dark:text-slate-400">Open Data Provider</dt>
                  <dd className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                    {health?.open_data_provider || '—'}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Database className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
                  <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                    Configured Data Sources ({sources.length})
                  </h2>
                </div>
                <Link
                  to="/admin/data-sources"
                  className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  Manage Sources
                </Link>
              </div>
              {sources.length === 0 ? (
                <p className="mt-4 text-xs text-slate-500">No open data sources registered.</p>
              ) : (
                <ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
                  {sources.map((src) => (
                    <li key={src.id} className="flex items-center justify-between py-3">
                      <div>
                        <p className="text-sm font-semibold text-slate-900 dark:text-white">
                          {src.name}
                        </p>
                        <p className="font-mono text-xs text-slate-500 dark:text-slate-400">
                          {src.provider_type} • v{src.dataset_version}
                        </p>
                      </div>
                      <span
                        className={`rounded-lg border px-2.5 py-0.5 text-xs font-semibold ${
                          src.is_enabled
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300'
                            : 'border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
                        }`}
                      >
                        {src.is_enabled ? 'Enabled' : 'Disabled'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-4 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                <Activity className="h-3.5 w-3.5" />
                <span>
                  Version {health?.version || '1.0.0'} • All profile changes create immutable
                  audit versions.
                </span>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
