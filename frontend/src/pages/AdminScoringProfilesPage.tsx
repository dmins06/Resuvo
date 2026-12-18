import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, Edit3, Loader2, Save, X } from 'lucide-react';
import { api } from '../services/api';
import { ErrorBanner, PageHeader, SuccessBanner } from '../components/ui';
import {
  CareerLevel,
  ScanType,
  type ScoringProfileResponse,
  type ScoringWeightItem,
} from '../types/api';
import { CAREER_LEVELS, formatCareerLevel, formatDateTime, formatScanType } from '../utils/format';

export function AdminScoringProfilesPage() {
  const queryClient = useQueryClient();
  const [scanFilter, setScanFilter] = useState<ScanType | ''>('');
  const [levelFilter, setLevelFilter] = useState<CareerLevel | ''>('');
  const [showHistorical, setShowHistorical] = useState(false);

  const [editingProfile, setEditingProfile] = useState<ScoringProfileResponse | null>(null);
  const [draftWeights, setDraftWeights] = useState<ScoringWeightItem[]>([]);
  const [draftDescription, setDraftDescription] = useState('');
  const [draftProvisional, setDraftProvisional] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const profilesQuery = useQuery({
    queryKey: ['admin', 'scoring-profiles'],
    queryFn: api.listScoringProfiles,
  });

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: {
        description?: string;
        is_provisional?: boolean;
        weights: ScoringWeightItem[];
      };
    }) => api.updateScoringProfile(id, payload),
    onSuccess: (createdVersion: ScoringProfileResponse) => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'scoring-profiles'] });
      queryClient.invalidateQueries({ queryKey: ['admin', 'health'] });
      setEditingProfile(null);
      setSuccessMsg(
        `Saved new version v${createdVersion.version} for "${createdVersion.name}". Historical versions remain preserved.`
      );
    },
  });

  const openEditor = (profile: ScoringProfileResponse) => {
    updateMutation.reset();
    setEditingProfile(profile);
    setDraftWeights(profile.weights.map((w) => ({ ...w })));
    setDraftDescription(profile.description || '');
    setDraftProvisional(profile.is_provisional);
  };

  const updateWeightValue = (index: number, raw: string) => {
    const parsed = Number.parseFloat(raw);
    const val = Number.isFinite(parsed) ? Math.max(0, Math.min(1, parsed)) : 0;
    setDraftWeights((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, weight: val } : item))
    );
  };

  const weightSum = draftWeights.reduce((acc, w) => acc + Number(w.weight || 0), 0);
  const isSumValid = Math.abs(weightSum - 1.0) <= 0.001;

  const handleSave = () => {
    if (!editingProfile || !isSumValid) return;
    updateMutation.mutate({
      id: editingProfile.id,
      payload: {
        description: draftDescription.trim() || undefined,
        is_provisional: draftProvisional,
        weights: draftWeights.map((w) => ({
          criterion_key: w.criterion_key,
          criterion_label: w.criterion_label,
          weight: Number(w.weight.toFixed(4)),
          description: w.description,
        })),
      },
    });
  };

  const profiles = (profilesQuery.data || []).filter((p) => {
    if (!showHistorical && !p.is_active) return false;
    if (scanFilter && p.scan_type !== scanFilter) return false;
    if (levelFilter && p.career_level !== levelFilter) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scoring Profiles"
        subtitle="Calibrate career-adaptive scoring weights. Every update creates a new active profile version while preserving historical runs."
      />

      <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      <ErrorBanner
        error={profilesQuery.error || updateMutation.error}
        onDismiss={() => updateMutation.reset()}
      />

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Filter profiles by scan type"
            value={scanFilter}
            onChange={(e) => setScanFilter(e.target.value as ScanType | '')}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
          >
            <option value="">All Scan Modes</option>
            <option value={ScanType.QUICK_SCAN}>Quick Scan</option>
            <option value={ScanType.DEEP_SCAN}>Deep Scan</option>
          </select>

          <select
            aria-label="Filter profiles by career level"
            value={levelFilter}
            onChange={(e) => setLevelFilter(e.target.value as CareerLevel | '')}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
          >
            <option value="">All Career Levels</option>
            {CAREER_LEVELS.map((lvl) => (
              <option key={lvl.value} value={lvl.value}>
                {lvl.label}
              </option>
            ))}
          </select>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-300">
          <input
            type="checkbox"
            checked={showHistorical}
            onChange={(e) => setShowHistorical(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Show Historical Versions
        </label>
      </div>

      {/* Weight Calibration Editor Modal/Drawer */}
      {editingProfile && (
        <div className="rounded-2xl border-2 border-indigo-500 bg-white p-6 shadow-md dark:bg-slate-900">
          <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
            <div>
              <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                Calibrating New Version (current: v{editingProfile.version})
              </span>
              <h2 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                {editingProfile.name}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {formatScanType(editingProfile.scan_type)} •{' '}
                {formatCareerLevel(editingProfile.career_level)}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setEditingProfile(null)}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Close editor"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  Profile Description
                </label>
                <input
                  type="text"
                  value={draftDescription}
                  onChange={(e) => setDraftDescription(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>
              <div className="flex items-end pb-2">
                <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={draftProvisional}
                    onChange={(e) => setDraftProvisional(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  Mark as Provisional Calibration
                </label>
              </div>
            </div>

            <div className="space-y-2.5">
              {draftWeights.map((w, idx) => (
                <div
                  key={w.criterion_key}
                  className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 sm:flex-row sm:items-center dark:border-slate-800 dark:bg-slate-950/60"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900 dark:text-white">
                      {w.criterion_label}
                    </p>
                    <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      {w.criterion_key}
                      {w.description ? ` — ${w.description}` : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <input
                      type="number"
                      min={0}
                      max={1}
                      step={0.01}
                      value={w.weight}
                      onChange={(e) => updateWeightValue(idx, e.target.value)}
                      className="tabular-nums w-24 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-right font-mono text-sm font-semibold text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                    />
                    <span className="tabular-nums w-12 text-right font-mono text-xs text-slate-500 dark:text-slate-400">
                      {Math.round(w.weight * 100)}%
                    </span>
                  </div>
                </div>
              ))}
            </div>

            {/* Live Sum Validator */}
            <div
              className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 ${
                isSumValid
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-200'
                  : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200'
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                {isSumValid ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <AlertCircle className="h-4 w-4 text-rose-600 dark:text-rose-400" />
                )}
                <span>
                  Total Weight Sum:{' '}
                  <code className="tabular-nums font-mono">{weightSum.toFixed(2)}</code> / 1.00
                </span>
              </div>
              <span className="text-xs">
                {isSumValid
                  ? 'Valid calibration — ready to publish new version.'
                  : 'Weights must sum to exactly 1.00 before saving.'}
              </span>
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setEditingProfile(null)}
                className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!isSumValid || updateMutation.isPending}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {updateMutation.isPending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="h-3.5 w-3.5" />
                )}
                Save as v{editingProfile.version + 1}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Profiles Grid */}
      {profilesQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading scoring profiles...
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {profiles.map((profile) => (
            <div
              key={profile.id}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                      {profile.name}
                    </h3>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      v{profile.version}
                    </span>
                    {profile.is_active ? (
                      <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        Active
                      </span>
                    ) : (
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                        Historical
                      </span>
                    )}
                    {profile.is_provisional && (
                      <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
                        Provisional
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                    {formatScanType(profile.scan_type)} • {formatCareerLevel(profile.career_level)}{' '}
                    • Created {formatDateTime(profile.created_at)}
                  </p>
                </div>

                {profile.is_active && (
                  <button
                    type="button"
                    onClick={() => openEditor(profile)}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-300"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Edit Weights
                  </button>
                )}
              </div>

              {profile.description && (
                <p className="mt-2.5 text-xs text-slate-600 dark:text-slate-300">
                  {profile.description}
                </p>
              )}

              <div className="mt-4 space-y-1.5 border-t border-slate-100 pt-3 dark:border-slate-800">
                {profile.weights.map((w) => (
                  <div
                    key={w.criterion_key}
                    className="flex items-center justify-between text-xs"
                  >
                    <span className="text-slate-700 dark:text-slate-300">{w.criterion_label}</span>
                    <span className="tabular-nums font-mono font-semibold text-slate-900 dark:text-white">
                      {w.weight.toFixed(2)} ({Math.round(w.weight * 100)}%)
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
