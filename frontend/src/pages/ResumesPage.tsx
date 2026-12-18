import { useState, type ChangeEvent, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  FileText,
  Loader2,
  Plus,
  Trash2,
  Upload,
  Zap,
} from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, ErrorBanner, PageHeader, SuccessBanner } from '../components/ui';
import type { ResumeResponse, ResumeVersionResponse } from '../types/api';
import { formatBytes, formatDateTime } from '../utils/format';

function ResumeDetailPanel({
  resumeId,
  onUploadedVersion,
}: {
  resumeId: string;
  onUploadedVersion: (msg: string) => void;
}) {
  const queryClient = useQueryClient();
  const [selectedVersionId, setSelectedVersionId] = useState<string>('');
  const [newFile, setNewFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ['resume', resumeId],
    queryFn: () => api.getResume(resumeId),
  });

  const versionMutation = useMutation({
    mutationFn: (file: File) => api.uploadResumeVersion(resumeId, file),
    onSuccess: (ver: ResumeVersionResponse) => {
      queryClient.invalidateQueries({ queryKey: ['resume', resumeId] });
      queryClient.invalidateQueries({ queryKey: ['resumes'] });
      setNewFile(null);
      setFileError(null);
      setSelectedVersionId(ver.id);
      onUploadedVersion(`Uploaded version v${ver.version_number} (${ver.original_filename}).`);
    },
  });

  const handleVersionFile = (e: ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const f = e.target.files?.[0] || null;
    if (!f) {
      setNewFile(null);
      return;
    }
    const lower = f.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
      setFileError('Only PDF and DOCX files are accepted.');
      setNewFile(null);
      return;
    }
    if (f.size > 5 * 1024 * 1024) {
      setFileError('File exceeds 5 MB maximum upload size.');
      setNewFile(null);
      return;
    }
    setNewFile(f);
  };

  if (detailQuery.isLoading) {
    return (
      <div className="flex items-center gap-2 border-t border-slate-100 p-5 text-sm text-slate-500 dark:border-slate-800">
        <Loader2 className="h-4 w-4 animate-spin" />
        Loading resume versions and parsed structure...
      </div>
    );
  }

  if (detailQuery.isError) {
    return (
      <div className="border-t border-slate-100 p-5 dark:border-slate-800">
        <ErrorBanner error={detailQuery.error} />
      </div>
    );
  }

  const detail = detailQuery.data;
  const versions = detail?.versions || [];
  const activeVersion =
    versions.find((v) => v.id === selectedVersionId) ||
    versions.find((v) => v.id === detail?.current_version_id) ||
    versions[0];

  const parsed = activeVersion?.parsed_json;
  const skills = Array.isArray(parsed?.skills) ? parsed.skills : [];
  const sections =
    parsed?.sections && typeof parsed.sections === 'object' ? Object.keys(parsed.sections) : [];

  return (
    <div className="space-y-5 border-t border-slate-200 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950/50">
      {/* Upload New Version Bar */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800 dark:bg-slate-900">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Upload Revision
          </p>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Add a new PDF or DOCX version to compare ATS improvements over time.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="file"
            accept=".pdf,.docx"
            onChange={handleVersionFile}
            className="max-w-[230px] text-xs text-slate-600 file:mr-2 file:rounded-lg file:border-0 file:bg-slate-100 file:px-2.5 file:py-1.5 file:text-xs file:font-semibold file:text-slate-700 hover:file:bg-slate-200 dark:text-slate-400 dark:file:bg-slate-800 dark:file:text-slate-200"
          />
          <button
            type="button"
            disabled={!newFile || versionMutation.isPending}
            onClick={() => newFile && versionMutation.mutate(newFile)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            {versionMutation.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Plus className="h-3.5 w-3.5" />
            )}
            Add Version
          </button>
        </div>
      </div>

      {(fileError || versionMutation.isError) && (
        <ErrorBanner
          message={fileError}
          error={versionMutation.error}
          onDismiss={() => {
            setFileError(null);
            versionMutation.reset();
          }}
        />
      )}

      {/* Version Tabs */}
      {versions.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {versions.map((v) => {
              const isSelected = activeVersion?.id === v.id;
              return (
                <button
                  key={v.id}
                  type="button"
                  onClick={() => setSelectedVersionId(v.id)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                    isSelected
                      ? 'border-indigo-600 bg-indigo-600 text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'
                  }`}
                >
                  v{v.version_number} • {v.original_filename}
                </button>
              );
            })}
          </div>

          {activeVersion && (
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Version Metadata &amp; Parse Diagnostics
                </h4>
                <dl className="mt-3 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt className="text-slate-500 dark:text-slate-400">Filename</dt>
                    <dd className="mt-0.5 truncate font-medium text-slate-900 dark:text-white">
                      {activeVersion.original_filename}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500 dark:text-slate-400">File Size</dt>
                    <dd className="tabular-nums mt-0.5 font-medium text-slate-900 dark:text-white">
                      {formatBytes(activeVersion.file_size_bytes)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500 dark:text-slate-400">Word Count</dt>
                    <dd className="tabular-nums mt-0.5 font-medium text-slate-900 dark:text-white">
                      {parsed?.word_count ?? '—'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500 dark:text-slate-400">Quantified Bullets</dt>
                    <dd className="tabular-nums mt-0.5 font-medium text-slate-900 dark:text-white">
                      {parsed?.quantified_achievements_count ?? '—'}
                    </dd>
                  </div>
                </dl>

                {activeVersion.parse_warnings.length > 0 && (
                  <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 dark:border-amber-900/70 dark:bg-amber-950/40">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-800 dark:text-amber-300">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Parse Warnings
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-700 dark:text-amber-200">
                      {activeVersion.parse_warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Detected Sections &amp; Extracted Skills
                </h4>

                <div className="mt-3">
                  <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Sections ({sections.length})
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {sections.length > 0 ? (
                      sections.map((sec) => (
                        <span
                          key={sec}
                          className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-medium capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        >
                          {sec.replace(/_/g, ' ')}
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-slate-400">No structured sections detected</span>
                    )}
                  </div>
                </div>

                <div className="mt-4">
                  <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Extracted Skills ({skills.length})
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {skills.length > 0 ? (
                      skills.slice(0, 24).map((skill) => (
                        <span
                          key={skill}
                          className="rounded-lg border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700 dark:border-indigo-900/70 dark:bg-indigo-950/60 dark:text-indigo-300"
                        >
                          {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-slate-400">No skill tokens extracted</span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function ResumesPage() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const resumesQuery = useQuery({
    queryKey: ['resumes'],
    queryFn: api.listResumes,
  });

  const uploadMutation = useMutation({
    mutationFn: ({ f, t }: { f: File; t?: string }) => api.uploadResume(f, t),
    onSuccess: (created: ResumeResponse) => {
      queryClient.invalidateQueries({ queryKey: ['resumes'] });
      setTitle('');
      setFile(null);
      setFormError(null);
      setExpandedId(created.id);
      setSuccessMsg(`Resume "${created.title}" uploaded and parsed.`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteResume(id),
    onSuccess: (_data, deletedId) => {
      queryClient.invalidateQueries({ queryKey: ['resumes'] });
      if (expandedId === deletedId) setExpandedId(null);
      setConfirmDeleteId(null);
      setSuccessMsg('Resume deleted.');
    },
  });

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setFormError(null);
    const picked = e.target.files?.[0] || null;
    if (!picked) {
      setFile(null);
      return;
    }
    const lower = picked.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
      setFormError('Invalid file format. Please upload a PDF (.pdf) or Word (.docx) document.');
      setFile(null);
      return;
    }
    if (picked.size > 5 * 1024 * 1024) {
      setFormError('File exceeds the 5 MB limit.');
      setFile(null);
      return;
    }
    setFile(picked);
    if (!title.trim()) {
      setTitle(picked.name.replace(/\.(pdf|docx)$/i, ''));
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSuccessMsg(null);
    if (!file) {
      setFormError('Please select a PDF or DOCX resume file to upload.');
      return;
    }
    uploadMutation.mutate({ f: file, t: title });
  };

  const resumes = resumesQuery.data || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Resumes"
        subtitle="Upload PDF or DOCX resumes, manage revisions, and inspect parsed ATS structure."
        actions={
          <Link
            to="/scan/quick"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700"
          >
            <Zap className="h-4 w-4" />
            Run Quick Scan
          </Link>
        }
      />

      <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      <ErrorBanner
        message={formError}
        error={uploadMutation.error || deleteMutation.error || resumesQuery.error}
        onDismiss={() => {
          setFormError(null);
          uploadMutation.reset();
          deleteMutation.reset();
        }}
      />

      {/* Upload Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
      >
        <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
          Upload New Resume
        </h2>
        <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
          Supported formats: PDF and DOCX up to 5 MB. Text and sections are extracted locally.
        </p>

        <div className="mt-4 grid gap-4 md:grid-cols-12 md:items-end">
          <div className="md:col-span-5">
            <label
              htmlFor="resume-title"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
            >
              Resume Title
            </label>
            <input
              id="resume-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Full-Stack Developer Resume"
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>

          <div className="md:col-span-5">
            <label
              htmlFor="resume-file"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
            >
              Resume File (.pdf / .docx)
            </label>
            <input
              id="resume-file"
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={handleFileChange}
              className="block w-full rounded-xl border border-slate-300 bg-white p-1.5 text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-indigo-700 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
            />
          </div>

          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={uploadMutation.isPending || !file}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {uploadMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Parsing...
                </>
              ) : (
                <>
                  <Upload className="h-4 w-4" />
                  Upload
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Resume List */}
      {resumesQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading your resumes...
        </div>
      ) : resumes.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No resumes uploaded yet"
          description="Upload your first PDF or DOCX resume above to inspect parsed sections, manage versions, and run ATS evaluations."
        />
      ) : (
        <div className="space-y-3">
          {resumes.map((resume) => {
            const isExpanded = expandedId === resume.id;
            return (
              <div
                key={resume.id}
                className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center">
                  <button
                    type="button"
                    onClick={() => setExpandedId(isExpanded ? null : resume.id)}
                    className="flex min-w-0 flex-1 items-start gap-3 text-left"
                  >
                    <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
                      {isExpanded ? (
                        <ChevronDown className="h-5 w-5" />
                      ) : (
                        <ChevronRight className="h-5 w-5" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-display truncate text-base font-bold text-slate-900 dark:text-white">
                          {resume.title}
                        </h3>
                        {resume.latest_version_number && (
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                            v{resume.latest_version_number}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        {resume.original_filename ? `${resume.original_filename} • ` : ''}
                        Updated {formatDateTime(resume.updated_at)}
                      </p>
                    </div>
                  </button>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setExpandedId(isExpanded ? null : resume.id)}
                      className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      {isExpanded ? 'Hide Versions' : 'Versions & Parse'}
                    </button>

                    {confirmDeleteId === resume.id ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={deleteMutation.isPending}
                          onClick={() => deleteMutation.mutate(resume.id)}
                          className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                        >
                          Confirm Delete
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(resume.id)}
                        className="inline-flex items-center gap-1 rounded-xl border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 transition hover:bg-rose-50 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <ResumeDetailPanel
                    resumeId={resume.id}
                    onUploadedVersion={(msg) => setSuccessMsg(msg)}
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
