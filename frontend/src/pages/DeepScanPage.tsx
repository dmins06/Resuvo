import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Briefcase, Loader2, PlusCircle, Target } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { ResumeSelector } from '../components/ResumeSelector';
import { ErrorBanner, PageHeader } from '../components/ui';
import { CareerLevel } from '../types/api';
import { CAREER_LEVELS, formatCareerLevel, formatDateTime } from '../utils/format';

export function DeepScanPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [resumeId, setResumeId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [careerLevel, setCareerLevel] = useState<CareerLevel>(
    user?.target_career_level || CareerLevel.JUNIOR
  );

  const [jdMode, setJdMode] = useState<'new' | 'saved'>('new');
  const [selectedJobId, setSelectedJobId] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [jobCompany, setJobCompany] = useState('');
  const [jobRawText, setJobRawText] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  const jobsQuery = useQuery({
    queryKey: ['jobs'],
    queryFn: api.listJobs,
  });

  const savedJobs = jobsQuery.data || [];

  const deepScanMutation = useMutation({
    mutationFn: async () => {
      let targetJobId = selectedJobId;
      if (jdMode === 'new') {
        const createdJob = await api.createJob({
          title: jobTitle.trim(),
          company: jobCompany.trim() || undefined,
          raw_text: jobRawText.trim(),
          career_level: careerLevel,
        });
        targetJobId = createdJob.id;
        queryClient.invalidateQueries({ queryKey: ['jobs'] });
      }
      return api.runDeepScan({
        resume_id: resumeId,
        resume_version_id: versionId || undefined,
        job_description_id: targetJobId,
        career_level: careerLevel,
      });
    },
    onSuccess: (analysis) => {
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      navigate(`/analysis/${analysis.id}`);
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!resumeId) {
      setValidationError('Please select or upload a resume first.');
      return;
    }

    if (jdMode === 'new') {
      if (jobTitle.trim().length < 2) {
        setValidationError('Please enter a Job Title (at least 2 characters).');
        return;
      }
      if (jobRawText.trim().length < 30) {
        setValidationError(
          'Please paste a full Job Description (at least 30 characters) for accurate matching.'
        );
        return;
      }
    } else if (!selectedJobId) {
      setValidationError('Please select a saved Job Description or switch to Create New JD.');
      return;
    }

    deepScanMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title="Deep Scan"
        subtitle="Benchmark your resume against a specific Job Description using keyword overlap, semantic similarity, and ESCO skill matching."
      />

      <ErrorBanner
        message={validationError}
        error={deepScanMutation.error || jobsQuery.error}
        onDismiss={() => {
          setValidationError(null);
          deepScanMutation.reset();
        }}
      />

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Step 1: Resume */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <ResumeSelector
            selectedResumeId={resumeId}
            selectedVersionId={versionId}
            onSelectResume={setResumeId}
            onSelectVersion={setVersionId}
          />
        </div>

        {/* Step 2: Job Description */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                Target Job Description
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Paste a new job posting or reuse one from your saved JD library.
              </p>
            </div>

            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 dark:border-slate-700 dark:bg-slate-800">
              <button
                type="button"
                onClick={() => setJdMode('new')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  jdMode === 'new'
                    ? 'bg-white text-slate-900 shadow-2xs dark:bg-slate-900 dark:text-white'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                <PlusCircle className="h-3.5 w-3.5" />
                New Job Posting
              </button>
              <button
                type="button"
                onClick={() => {
                  setJdMode('saved');
                  if (!selectedJobId && savedJobs.length > 0) {
                    setSelectedJobId(savedJobs[0].id);
                  }
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  jdMode === 'saved'
                    ? 'bg-white text-slate-900 shadow-2xs dark:bg-slate-900 dark:text-white'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                <Briefcase className="h-3.5 w-3.5" />
                Saved JDs ({savedJobs.length})
              </button>
            </div>
          </div>

          {jdMode === 'new' ? (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="jd-title"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
                  >
                    Job Title
                  </label>
                  <input
                    id="jd-title"
                    type="text"
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                    placeholder="e.g. Senior Backend Python Engineer"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
                <div>
                  <label
                    htmlFor="jd-company"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
                  >
                    Company (optional)
                  </label>
                  <input
                    id="jd-company"
                    type="text"
                    value={jobCompany}
                    onChange={(e) => setJobCompany(e.target.value)}
                    placeholder="e.g. Acme Cloud"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="jd-raw"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
                >
                  Full Job Description Text
                </label>
                <textarea
                  id="jd-raw"
                  rows={8}
                  value={jobRawText}
                  onChange={(e) => setJobRawText(e.target.value)}
                  placeholder="Paste the responsibilities, required skills, qualifications, and experience expectations..."
                  className="w-full rounded-xl border border-slate-300 bg-white p-3.5 text-sm leading-relaxed text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>
            </div>
          ) : jobsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-6 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading saved job descriptions...
            </div>
          ) : savedJobs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-600 dark:border-slate-700 dark:text-slate-400">
              No saved Job Descriptions yet. Switch to <strong>New Job Posting</strong> to paste
              one—it will automatically be saved for future scans.
            </div>
          ) : (
            <div className="space-y-3">
              <select
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                {savedJobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title}
                    {job.company ? ` @ ${job.company}` : ''} (
                    {job.career_level ? formatCareerLevel(job.career_level) : 'Any Level'})
                  </option>
                ))}
              </select>

              {selectedJobId && (
                (() => {
                  const chosen = savedJobs.find((j) => j.id === selectedJobId);
                  if (!chosen) return null;
                  return (
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs dark:border-slate-800 dark:bg-slate-950/60">
                      <div className="flex items-center justify-between text-slate-500 dark:text-slate-400">
                        <span className="font-semibold text-slate-800 dark:text-slate-200">
                          {chosen.title}
                          {chosen.company ? ` — ${chosen.company}` : ''}
                        </span>
                        <span>Saved {formatDateTime(chosen.created_at)}</span>
                      </div>
                      <p className="mt-2 line-clamp-4 whitespace-pre-line text-slate-600 dark:text-slate-400">
                        {chosen.raw_text}
                      </p>
                    </div>
                  );
                })()
              )}
            </div>
          )}
        </div>

        {/* Step 3: Career Level */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <label
            htmlFor="deep-career-level"
            className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
          >
            Evaluation Career Level
          </label>
          <select
            id="deep-career-level"
            value={careerLevel}
            onChange={(e) => setCareerLevel(e.target.value as CareerLevel)}
            className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          >
            {CAREER_LEVELS.map((lvl) => (
              <option key={lvl.value} value={lvl.value}>
                {lvl.label} — {lvl.description}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center justify-end">
          <button
            type="submit"
            disabled={deepScanMutation.isPending || !resumeId}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {deepScanMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Running Deep Scan...
              </>
            ) : (
              <>
                <Target className="h-4 w-4" />
                Run Deep Scan
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
