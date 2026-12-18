import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Cpu,
  Database,
  FileWarning,
  Layers,
  Loader2,
  Sparkles,
  Target,
  ThumbsUp,
  Zap,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { ErrorBanner, PageHeader } from '../components/ui';
import { AnalysisStatus, ScanType } from '../types/api';
import {
  formatCareerLevel,
  formatDateTime,
  formatScanType,
  formatScore,
  getPriorityBadgeClasses,
  getScoreColorClass,
  getStatusBadgeClasses,
} from '../utils/format';

export function AnalysisResultPage() {
  const { id } = useParams<{ id: string }>();

  const analysisQuery = useQuery({
    queryKey: ['analysis', id],
    queryFn: () => api.getAnalysis(id!),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === AnalysisStatus.PENDING || status === AnalysisStatus.PROCESSING) {
        return 2000;
      }
      return false;
    },
  });

  if (analysisQuery.isLoading) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-20">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-600 dark:text-indigo-400" />
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Loading evaluation report...
        </p>
      </div>
    );
  }

  if (analysisQuery.isError) {
    return (
      <div className="space-y-4">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to History
        </Link>
        <ErrorBanner error={analysisQuery.error} />
      </div>
    );
  }

  const data = analysisQuery.data;
  if (!data) return null;

  const isInProgress =
    data.status === AnalysisStatus.PENDING || data.status === AnalysisStatus.PROCESSING;

  const chartData = data.criterion_scores.map((c) => ({
    name: c.label,
    score: Math.round(c.score),
  }));

  const sortedRecommendations = [...data.recommendations].sort((a, b) => {
    const rank = { HIGH: 0, MEDIUM: 1, LOW: 2 };
    return (rank[a.priority] ?? 3) - (rank[b.priority] ?? 3);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Analysis History
        </Link>

        <div className="flex items-center gap-2">
          <Link
            to="/scan/quick"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <Zap className="h-3.5 w-3.5" />
            New Quick Scan
          </Link>
          <Link
            to="/scan/deep"
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            <Target className="h-3.5 w-3.5" />
            New Deep Scan
          </Link>
        </div>
      </div>

      <PageHeader
        title={data.resume_title || 'Evaluation Report'}
        subtitle={`${formatScanType(data.scan_type)} • ${formatCareerLevel(
          data.career_level
        )} • Created ${formatDateTime(data.created_at)}`}
        actions={
          <span
            className={`rounded-xl border px-3 py-1.5 text-xs font-bold ${getStatusBadgeClasses(
              data.status
            )}`}
          >
            {data.status}
          </span>
        }
      />

      {isInProgress && (
        <div className="flex items-center gap-3 rounded-2xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-800 dark:border-indigo-900/70 dark:bg-indigo-950/50 dark:text-indigo-200">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600 dark:text-indigo-400" />
          <span>
            This evaluation is currently <strong>{data.status}</strong>. This view updates
            automatically when scoring completes.
          </span>
        </div>
      )}

      {data.status === AnalysisStatus.FAILED && (
        <ErrorBanner
          message={
            data.error_message ||
            'Evaluation failed during processing. Please verify your resume file and retry.'
          }
        />
      )}

      {/* Overall Score & Provenance Strip */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Overall ATS Score
          </p>
          <div className="mt-3 flex items-baseline gap-2">
            <span
              className={`font-display tabular-nums text-5xl font-extrabold ${getScoreColorClass(
                data.overall_score
              )}`}
            >
              {formatScore(data.overall_score)}
            </span>
            <span className="text-base font-medium text-slate-400">/ 100</span>
          </div>

          {/* Sub-metrics for Deep Scan / Keyword */}
          <div className="mt-5 grid grid-cols-3 gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
            <div>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                Keyword Fit
              </p>
              <p className="tabular-nums mt-0.5 text-lg font-bold text-slate-900 dark:text-white">
                {data.keyword_match_score !== null && data.keyword_match_score !== undefined
                  ? `${Math.round(data.keyword_match_score)}%`
                  : '—'}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                Semantic Sim.
              </p>
              <p className="tabular-nums mt-0.5 text-lg font-bold text-slate-900 dark:text-white">
                {data.semantic_similarity_score !== null &&
                data.semantic_similarity_score !== undefined
                  ? `${Math.round(data.semantic_similarity_score)}%`
                  : '—'}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                Experience Fit
              </p>
              <p className="tabular-nums mt-0.5 text-lg font-bold text-slate-900 dark:text-white">
                {data.experience_match_score !== null && data.experience_match_score !== undefined
                  ? `${Math.round(data.experience_match_score)}%`
                  : data.scan_type === ScanType.QUICK_SCAN
                    ? 'N/A'
                    : '—'}
              </p>
            </div>
          </div>

          {/* Provenance Badges */}
          <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              <Layers className="h-3.5 w-3.5 text-indigo-500" />
              Profile v{data.scoring_profile_version ?? 1}
            </span>
            {data.open_data_source && (
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 font-mono text-[11px] font-medium text-emerald-700 dark:border-emerald-900/70 dark:bg-emerald-950/60 dark:text-emerald-300">
                <Database className="h-3.5 w-3.5" />
                {data.open_data_source}
                {data.open_data_version ? ` (${data.open_data_version})` : ''}
              </span>
            )}
            {data.ai_provider_used && (
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 font-mono text-[11px] font-medium text-indigo-700 dark:border-indigo-900/70 dark:bg-indigo-950/60 dark:text-indigo-300">
                <Cpu className="h-3.5 w-3.5" />
                {data.ai_provider_used}
              </span>
            )}
          </div>
        </div>

        {/* Criterion Breakdown BarChart */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4">
            <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
              Criterion Scores
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Evaluation breakdown for {formatCareerLevel(data.career_level)} (
              {formatScanType(data.scan_type)})
            </p>
          </div>

          {chartData.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={chartData}
                  layout="vertical"
                  margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} />
                  <XAxis
                    type="number"
                    domain={[0, 100]}
                    tick={{ fontSize: 11, fill: '#64748b' }}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={140}
                    tick={{ fontSize: 11, fill: '#64748b' }}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: '12px',
                      border: '1px solid #e2e8f0',
                      fontSize: '12px',
                    }}
                    formatter={(value: number) => [`${value}/100`, 'Criterion Score']}
                  />
                  <Bar dataKey="score" radius={[0, 6, 6, 0]} barSize={20}>
                    {chartData.map((entry, idx) => (
                      <Cell
                        key={`cell-${idx}`}
                        fill={
                          entry.score >= 80
                            ? '#059669'
                            : entry.score >= 60
                              ? '#4f46e5'
                              : entry.score >= 40
                                ? '#d97706'
                                : '#dc2626'
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-12 text-center text-sm text-slate-500">
              No criterion scores available for this evaluation.
            </p>
          )}
        </div>
      </div>

      {/* Skills Match & Gap Chips */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
            <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
              Matched Skills ({data.matched_skills.length})
            </h2>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {data.matched_skills.length > 0 ? (
              data.matched_skills.map((skill) => (
                <span
                  key={skill}
                  className="rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 dark:border-emerald-900/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                >
                  {skill}
                </span>
              ))
            ) : (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                No matched skills recorded.
              </p>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-rose-600 dark:text-rose-400" />
            <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
              Missing / Unverified Skills ({data.missing_skills.length})
            </h2>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {data.missing_skills.length > 0 ? (
              data.missing_skills.map((skill) => (
                <span
                  key={skill}
                  className="rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/60 dark:text-rose-300"
                >
                  {skill}
                </span>
              ))
            ) : (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                No missing skills detected for this evaluation.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Strengths & Issues */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <ThumbsUp className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
              Key Strengths
            </h2>
          </div>
          {data.strengths.length > 0 ? (
            <ul className="mt-4 space-y-2.5">
              {data.strengths.map((s, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2.5 text-sm text-slate-700 dark:text-slate-300"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  <span>{s}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-xs text-slate-500">No strengths recorded.</p>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <FileWarning className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
              Detected Issues
            </h2>
          </div>
          {data.issues.length > 0 ? (
            <ul className="mt-4 space-y-2.5">
              {data.issues.map((issue, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2.5 text-sm text-slate-700 dark:text-slate-300"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                  <span>{issue}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-xs text-slate-500">No issues flagged.</p>
          )}
        </div>
      </div>

      {/* Prioritized Evidence-Based AI Recommendations */}
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 className="font-display text-lg font-bold text-slate-900 dark:text-white">
            Prioritized Evidence-Based Recommendations ({sortedRecommendations.length})
          </h2>
        </div>

        {sortedRecommendations.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            No recommendations generated for this scan.
          </div>
        ) : (
          <div className="grid gap-4">
            {sortedRecommendations.map((rec) => (
              <div
                key={rec.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-lg border px-2 py-0.5 text-[11px] font-bold ${getPriorityBadgeClasses(
                        rec.priority
                      )}`}
                    >
                      {rec.priority} PRIORITY
                    </span>
                    <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {rec.criterion}
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">
                    Source: {rec.source}
                  </span>
                </div>

                <h3 className="font-display mt-3 text-base font-bold text-slate-900 dark:text-white">
                  {rec.issue}
                </h3>
                <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
                  {rec.explanation}
                </p>

                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Cited Evidence
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                      {rec.evidence}
                    </p>
                  </div>
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 dark:border-emerald-900/60 dark:bg-emerald-950/30">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                      Suggested Improvement
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-emerald-900 dark:text-emerald-200">
                      {rec.suggested_improvement}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
