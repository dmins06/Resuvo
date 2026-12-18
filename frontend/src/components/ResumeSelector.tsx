import { useEffect, useState, type ChangeEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, FileText, Loader2, Plus, Upload } from 'lucide-react';
import { api } from '../services/api';
import { ErrorBanner } from './ui';
import type { ResumeResponse } from '../types/api';
import { formatBytes, formatDateTime } from '../utils/format';

interface ResumeSelectorProps {
  selectedResumeId: string;
  selectedVersionId: string;
  onSelectResume: (resumeId: string) => void;
  onSelectVersion: (versionId: string) => void;
}

export function ResumeSelector({
  selectedResumeId,
  selectedVersionId,
  onSelectResume,
  onSelectVersion,
}: ResumeSelectorProps) {
  const queryClient = useQueryClient();
  const [showUpload, setShowUpload] = useState(false);
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const resumesQuery = useQuery({
    queryKey: ['resumes'],
    queryFn: api.listResumes,
  });

  const detailQuery = useQuery({
    queryKey: ['resume', selectedResumeId],
    queryFn: () => api.getResume(selectedResumeId),
    enabled: Boolean(selectedResumeId),
  });

  const resumes = resumesQuery.data || [];

  // Auto-select first resume if none chosen yet
  useEffect(() => {
    if (!selectedResumeId && resumes.length > 0) {
      onSelectResume(resumes[0].id);
    }
  }, [resumes, selectedResumeId, onSelectResume]);

  // Sync default version when resume detail loads
  useEffect(() => {
    const detail = detailQuery.data;
    if (!detail) return;
    const versions = detail.versions || [];
    if (versions.length === 0) return;
    const stillValid = versions.some((v) => v.id === selectedVersionId);
    if (!stillValid) {
      onSelectVersion(detail.current_version_id || versions[0].id);
    }
  }, [detailQuery.data, selectedVersionId, onSelectVersion]);

  const uploadMutation = useMutation({
    mutationFn: ({ file, title }: { file: File; title?: string }) => api.uploadResume(file, title),
    onSuccess: (created: ResumeResponse) => {
      queryClient.invalidateQueries({ queryKey: ['resumes'] });
      onSelectResume(created.id);
      if (created.current_version_id) {
        onSelectVersion(created.current_version_id);
      }
      setShowUpload(false);
      setUploadFile(null);
      setUploadTitle('');
      setLocalError(null);
    },
  });

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setLocalError(null);
    const file = e.target.files?.[0] || null;
    if (!file) {
      setUploadFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
      setLocalError('Only PDF and DOCX files are supported.');
      setUploadFile(null);
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setLocalError('File exceeds the 5 MB upload limit.');
      setUploadFile(null);
      return;
    }
    setUploadFile(file);
    if (!uploadTitle) {
      setUploadTitle(file.name.replace(/\.(pdf|docx)$/i, ''));
    }
  };

  const handleInlineUpload = () => {
    if (!uploadFile) {
      setLocalError('Please choose a PDF or DOCX resume file.');
      return;
    }
    uploadMutation.mutate({ file: uploadFile, title: uploadTitle });
  };

  const versions = detailQuery.data?.versions || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400">
          Select Resume &amp; Version
        </label>
        <button
          type="button"
          onClick={() => setShowUpload((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-950"
        >
          <Plus className="h-3.5 w-3.5" />
          {showUpload ? 'Cancel Upload' : 'Upload New Resume'}
        </button>
      </div>

      {showUpload && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 dark:border-indigo-900/70 dark:bg-indigo-950/30">
          <ErrorBanner
            message={localError}
            error={uploadMutation.error}
            onDismiss={() => {
              setLocalError(null);
              uploadMutation.reset();
            }}
            className="mb-3"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Resume Title (optional)
              </label>
              <input
                type="text"
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
                placeholder="e.g. Backend Engineer CV"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                PDF or DOCX File (max 5 MB)
              </label>
              <input
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={handleFileChange}
                className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-600 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-white hover:file:bg-indigo-700 dark:text-slate-400"
              />
            </div>
          </div>
          <div className="mt-3 flex justify-end">
            <button
              type="button"
              disabled={uploadMutation.isPending || !uploadFile}
              onClick={handleInlineUpload}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
            >
              {uploadMutation.isPending ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Uploading &amp; Parsing...
                </>
              ) : (
                <>
                  <Upload className="h-3.5 w-3.5" />
                  Upload &amp; Select
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {resumesQuery.isLoading ? (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading your resumes...
        </div>
      ) : resumesQuery.isError ? (
        <ErrorBanner error={resumesQuery.error} />
      ) : resumes.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-400">
          No resumes uploaded yet. Click <strong>Upload New Resume</strong> above to add a PDF or
          DOCX file.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="select-resume"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Resume Document
            </label>
            <select
              id="select-resume"
              value={selectedResumeId}
              onChange={(e) => {
                onSelectResume(e.target.value);
                onSelectVersion('');
              }}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            >
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                  {r.latest_version_number ? ` (v${r.latest_version_number})` : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="select-version"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Parsed Version
            </label>
            {detailQuery.isLoading ? (
              <div className="flex h-[42px] items-center gap-2 rounded-xl border border-slate-200 px-3 text-xs text-slate-500 dark:border-slate-800">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Loading versions...
              </div>
            ) : versions.length > 0 ? (
              <select
                id="select-version"
                value={selectedVersionId}
                onChange={(e) => onSelectVersion(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                {versions.map((v) => (
                  <option key={v.id} value={v.id}>
                    v{v.version_number} — {v.original_filename} ({formatBytes(v.file_size_bytes)})
                  </option>
                ))}
              </select>
            ) : (
              <div className="flex h-[42px] items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <FileText className="h-3.5 w-3.5" />
                Latest version auto-selected
              </div>
            )}
          </div>
        </div>
      )}

      {detailQuery.data && versions.length > 0 && selectedVersionId && (
        (() => {
          const activeVer = versions.find((v) => v.id === selectedVersionId);
          if (!activeVer) return null;
          return (
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl bg-slate-100/80 px-3.5 py-2 text-xs text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
              <span className="inline-flex items-center gap-1 font-medium text-emerald-700 dark:text-emerald-400">
                <Check className="h-3.5 w-3.5" />
                Ready: v{activeVer.version_number}
              </span>
              <span>File: {activeVer.original_filename}</span>
              <span>Uploaded: {formatDateTime(activeVer.created_at)}</span>
              {activeVer.parse_warnings.length > 0 && (
                <span className="font-medium text-amber-600 dark:text-amber-400">
                  {activeVer.parse_warnings.length} parse warning(s)
                </span>
              )}
            </div>
          );
        })()
      )}
    </div>
  );
}
