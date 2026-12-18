import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Database, ExternalLink, Loader2, Power } from 'lucide-react';
import { api } from '../services/api';
import { ErrorBanner, PageHeader, SuccessBanner } from '../components/ui';
import type { DataSourceResponse } from '../types/api';
import { formatDateTime } from '../utils/format';

export function AdminDataSourcesPage() {
  const queryClient = useQueryClient();
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ['admin', 'data-sources'],
    queryFn: api.listDataSources,
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_enabled }: { id: string; is_enabled: boolean }) =>
      api.updateDataSource(id, { is_enabled }),
    onSuccess: (updated: DataSourceResponse) => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'data-sources'] });
      setSuccessMsg(
        `${updated.name} is now ${updated.is_enabled ? 'enabled' : 'disabled'}.`
      );
    },
  });

  const sources = sourcesQuery.data || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Open Data Sources"
        subtitle="Manage external occupational taxonomy feeds (such as ESCO) and fallback dataset provenance."
      />

      <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      <ErrorBanner
        error={sourcesQuery.error || toggleMutation.error}
        onDismiss={() => toggleMutation.reset()}
      />

      {sourcesQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading data sources...
        </div>
      ) : (
        <div className="grid gap-4">
          {sources.map((src) => (
            <div
              key={src.id}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Database className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                    <h2 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                      {src.name}
                    </h2>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {src.provider_type}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${
                        src.is_enabled
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300'
                          : 'border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
                      }`}
                    >
                      {src.is_enabled ? 'Enabled' : 'Disabled'} • {src.status}
                    </span>
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    {src.attribution_text}
                  </p>

                  <div className="flex flex-wrap items-center gap-x-5 gap-y-1 pt-1 text-xs text-slate-500 dark:text-slate-400">
                    <span>
                      Dataset Version:{' '}
                      <code className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                        {src.dataset_version}
                      </code>
                    </span>
                    <span>Last Checked: {formatDateTime(src.last_checked_at)}</span>
                    {src.base_url && (
                      <a
                        href={src.base_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-indigo-600 hover:underline dark:text-indigo-400"
                      >
                        {src.base_url}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={toggleMutation.isPending}
                  onClick={() =>
                    toggleMutation.mutate({ id: src.id, is_enabled: !src.is_enabled })
                  }
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl border px-4 py-2 text-xs font-semibold transition ${
                    src.is_enabled
                      ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300'
                      : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300'
                  }`}
                >
                  <Power className="h-3.5 w-3.5" />
                  {src.is_enabled ? 'Disable Source' : 'Enable Source'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
