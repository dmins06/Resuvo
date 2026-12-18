import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  BarChart3,
  FileText,
  History,
  Loader2,
  Target,
  TrendingUp,
  Upload,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { EmptyState, ErrorBanner, PageHeader } from '../components/ui';
import { AnalysisStatus, ScanType } from '../types/api';
import {
  formatCareerLevel,
  formatDateTime,
  formatScanType,
  formatScore,
  formatShortDate,
  getScoreBadgeClasses,
  getScoreColorClass,
  getStatusBadgeClasses,
} from '../utils/format';

export function DashboardPage() {
  const { user } = useAuth();

  const resumesQuery = useQuery({
    queryKey: ['resumes'],
    queryFn: api.listResumes,
  });

  const analysesQuery = useQuery({
    queryKey: ['analyses'],
    queryFn: () => api.listAnalyses(),
  });

  const resumes = resumesQuery.data || [];
  const analyses = analysesQuery.data || [];

  const completedAnalyses = useMemo(
    () =>
      analyses.filter(
        (a) => a.status === AnalysisStatus.COMPLETED && typeof a.overall_score === 'number'
      ),
    [analyses]
  );

  const latestOverall = completedAnalyses[0]?.overall_score ?? null;
  const latestDeepScan = completedAnalyses.find((a) => a.scan_type === ScanType.DEEP_SCAN);
  const latestJobMatch = latestDeepScan?.overall_score ?? null;

  const chartData = useMemo(() => {
    return [...completedAnalyses]
      .reverse()
      .slice(-12)
      .map((item, index) => ({
        index: index + 1,
        label: formatShortDate(item.completed_at || item.created_at),
        overall: Math.round(item.overall_score ?? 0),
        keyword:
          typeof item.keyword_match_score === 'number'
            ? Math.round(item.keyword_match_score)
            : null,
        scanType: formatScanType(item.scan_type),
        resumeTitle: item.resume_title || 'Resume',
      }));
  }, [completedAnalyses]);

  const recentAnalyses = analyses.slice(0, 6);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0] || 'Candidate'}`}
        subtitle={`Target Career Level: ${formatCareerLevel(user?.target_career_level)} • Track your ATS readiness and job alignment over time.`}
        actions={
          <>
            <Link
              to="/resumes"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <Upload className="h-4 w-4" />
              Upload Resume
            </Link>
            <Link
              to="/scan/quick"
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700"
            >
              <Zap className="h-4 w-4" />
              Quick Scan
            </Link>
            <Link
              to="/scan/deep"
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-3.5 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-emerald-700"
            >
              <Target className="h-4 w-4" />
              Deep Scan
            </Link>
          </>
        }
      />

      {(resumesQuery.isError || analysesQuery.isError) && (
        <ErrorBanner error={resumesQuery.error || analysesQuery.error} />
      )}

      {/* KPI Metrics Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Latest ATS Score
            </span>
            <TrendingUp className="h-4 w-4 text-indigo-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-1.5">
            <span
              className={`font-display tabular-nums text-3xl font-bold ${getScoreColorClass(
                latestOverall
              )}`}
            >
              {formatScore(latestOverall)}
            </span>
            {latestOverall !== null && (
              <span className="text-xs font-medium text-slate-400">/ 100</span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {completedAnalyses[0]
              ? `${formatScanType(completedAnalyses[0].scan_type)} (${formatCareerLevel(
                  completedAnalyses[0].career_level
                )})`
              : 'No completed scans yet'}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Latest Job Match
            </span>
            <Target className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-1.5">
            <span
              className={`font-display tabular-nums text-3xl font-bold ${getScoreColorClass(
                latestJobMatch
              )}`}
            >
              {formatScore(latestJobMatch)}
            </span>
            {latestJobMatch !== null && (
              <span className="text-xs font-medium text-slate-400">/ 100</span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {latestDeepScan
              ? `From Deep Scan on ${formatShortDate(
                  latestDeepScan.completed_at || latestDeepScan.created_at
                )}`
              : 'Run a Deep Scan against a JD'}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Resume Documents
            </span>
            <FileText className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-3">
            <span className="font-display tabular-nums text-3xl font-bold text-slate-900 dark:text-white">
              {resumesQuery.isLoading ? '—' : resumes.length}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Version-tracked PDF &amp; DOCX files
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Total Analyses
            </span>
            <BarChart3 className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-3">
            <span className="font-display tabular-nums text-3xl font-bold text-slate-900 dark:text-white">
              {analysesQuery.isLoading ? '—' : analyses.length}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {completedAnalyses.length} completed evaluations
          </p>
        </div>
      </div>

      {/* Main Content Grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Score History Chart */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                ATS Score Progression
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Overall score trend across your recent completed evaluations
              </p>
            </div>
          </div>

          {analysesQuery.isLoading ? (
            <div className="flex h-64 items-center justify-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading score history...
            </div>
          ) : chartData.length === 0 ? (
            <EmptyState
              icon={<BarChart3 className="h-6 w-6" />}
              title="No completed evaluations yet"
              description="Upload a resume and run a Quick Scan or Deep Scan to track your ATS score progression."
              action={
                <Link
                  to="/scan/quick"
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Zap className="h-3.5 w-3.5" />
                  Run First Quick Scan
                </Link>
              }
            />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="resuvoOverall" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: '12px',
                      border: '1px solid #e2e8f0',
                      fontSize: '12px',
                    }}
                    formatter={(value: number, name: string) => [
                      `${value} / 100`,
                      name === 'overall' ? 'Overall ATS Score' : 'Keyword Match',
                    ]}
                  />
                  <Area
                    type="monotone"
                    dataKey="overall"
                    stroke="#4f46e5"
                    strokeWidth={2.5}
                    fillOpacity={1}
                    fill="url(#resuvoOverall)"
                    dot={{ r: 4, fill: '#4f46e5' }}
                    activeDot={{ r: 6 }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Recent Analyses */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                Recent Evaluations
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Click any run to inspect full scoring evidence
              </p>
            </div>
            <Link
              to="/history"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
            >
              View All
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {analysesQuery.isLoading ? (
            <div className="flex h-48 items-center justify-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading evaluations...
            </div>
          ) : recentAnalyses.length === 0 ? (
            <EmptyState
              icon={<History className="h-6 w-6" />}
              title="No scans recorded"
              description="Your Quick Scans and Deep Scans will appear here."
            />
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {recentAnalyses.map((item) => (
                <Link
                  key={item.id}
                  to={`/analysis/${item.id}`}
                  className="flex items-center justify-between gap-3 py-3 transition hover:bg-slate-50/70 dark:hover:bg-slate-800/40"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                        {item.resume_title || 'Resume Evaluation'}
                      </span>
                      <span
                        className={`rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${getStatusBadgeClasses(
                          item.status
                        )}`}
                      >
                        {item.status}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                      {formatScanType(item.scan_type)} • {formatCareerLevel(item.career_level)} •{' '}
                      {formatDateTime(item.created_at)}
                    </p>
                  </div>
                  <span
                    className={`tabular-nums shrink-0 rounded-xl border px-2.5 py-1 text-xs font-bold ${getScoreBadgeClasses(
                      item.overall_score
                    )}`}
                  >
                    {item.overall_score !== null && item.overall_score !== undefined
                      ? `${Math.round(item.overall_score)}%`
                      : '—'}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
