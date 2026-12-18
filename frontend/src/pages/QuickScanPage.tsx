import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Loader2, Sparkles, Zap } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { ResumeSelector } from '../components/ResumeSelector';
import { ErrorBanner, PageHeader } from '../components/ui';
import { CareerLevel } from '../types/api';
import { CAREER_LEVELS } from '../utils/format';

export function QuickScanPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [resumeId, setResumeId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [careerLevel, setCareerLevel] = useState<CareerLevel>(
    user?.target_career_level || CareerLevel.JUNIOR
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  const scanMutation = useMutation({
    mutationFn: api.runQuickScan,
    onSuccess: (analysis) => {
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      navigate(`/analysis/${analysis.id}`);
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!resumeId) {
      setValidationError('Please select or upload a resume before running a Quick Scan.');
      return;
    }
    scanMutation.mutate({
      resume_id: resumeId,
      resume_version_id: versionId || undefined,
      career_level: careerLevel,
    });
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title="Quick Scan"
        subtitle="Audit your resume against ATS structural standards, quantified impact, and ESCO skill expectations for your target career level."
      />

      <ErrorBanner
        message={validationError}
        error={scanMutation.error}
        onDismiss={() => {
          setValidationError(null);
          scanMutation.reset();
        }}
      />

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <ResumeSelector
            selectedResumeId={resumeId}
            selectedVersionId={versionId}
            onSelectResume={setResumeId}
            onSelectVersion={setVersionId}
          />
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                Target Career Level
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Resuvo selects the active scoring profile calibrated for this career stage.
              </p>
            </div>
            <Sparkles className="h-4 w-4 text-indigo-500" />
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {CAREER_LEVELS.map((lvl) => {
              const selected = careerLevel === lvl.value;
              return (
                <button
                  key={lvl.value}
                  type="button"
                  onClick={() => setCareerLevel(lvl.value)}
                  className={`flex flex-col rounded-xl border p-3.5 text-left transition ${
                    selected
                      ? 'border-indigo-600 bg-indigo-50/70 ring-2 ring-indigo-600/20 dark:border-indigo-500 dark:bg-indigo-950/50'
                      : 'border-slate-200 bg-slate-50/60 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950/40 dark:hover:border-slate-700'
                  }`}
                >
                  <span
                    className={`font-display text-sm font-bold ${
                      selected
                        ? 'text-indigo-700 dark:text-indigo-300'
                        : 'text-slate-900 dark:text-white'
                    }`}
                  >
                    {lvl.label}
                  </span>
                  <span className="mt-1 text-[11px] leading-snug text-slate-600 dark:text-slate-400">
                    {lvl.description}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-center justify-end gap-3">
          <button
            type="submit"
            disabled={scanMutation.isPending || !resumeId}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {scanMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Evaluating Resume...
              </>
            ) : (
              <>
                <Zap className="h-4 w-4" />
                Run Quick Scan
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
