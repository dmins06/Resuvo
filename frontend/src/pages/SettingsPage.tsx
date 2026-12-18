import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { AlertTriangle, Loader2, Save, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { ErrorBanner, PageHeader, SuccessBanner } from '../components/ui';
import { CareerLevel } from '../types/api';
import { CAREER_LEVELS } from '../utils/format';

export function SettingsPage() {
  const { user, refreshUser, logout } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [targetLevel, setTargetLevel] = useState<CareerLevel>(
    user?.target_career_level || CareerLevel.JUNIOR
  );
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [confirmText, setConfirmText] = useState('');
  const [showDeletePanel, setShowDeletePanel] = useState(false);

  const updateMutation = useMutation({
    mutationFn: api.updateMe,
    onSuccess: async () => {
      await refreshUser();
      setSuccessMsg('Profile preferences updated.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteMe,
    onSuccess: () => {
      logout();
      navigate('/', { replace: true });
    },
  });

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    setSuccessMsg(null);
    updateMutation.mutate({
      full_name: fullName.trim(),
      target_career_level: targetLevel,
    });
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Account Settings"
        subtitle="Manage your profile details, default target career level, and account lifecycle."
      />

      <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      <ErrorBanner
        error={updateMutation.error || deleteMutation.error}
        onDismiss={() => {
          updateMutation.reset();
          deleteMutation.reset();
        }}
      />

      {/* Profile Preferences Form */}
      <form
        onSubmit={handleSave}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
      >
        <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
          Profile &amp; Evaluation Defaults
        </h2>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="settings-email"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400"
            >
              Email Address
            </label>
            <input
              id="settings-email"
              type="email"
              disabled
              value={user?.email || ''}
              className="w-full cursor-not-allowed rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400"
            />
          </div>

          <div>
            <label
              htmlFor="settings-name"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
            >
              Full Name
            </label>
            <input
              id="settings-name"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="settings-level"
            className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400"
          >
            Target Career Level
          </label>
          <select
            id="settings-level"
            value={targetLevel}
            onChange={(e) => setTargetLevel(e.target.value as CareerLevel)}
            className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          >
            {CAREER_LEVELS.map((lvl) => (
              <option key={lvl.value} value={lvl.value}>
                {lvl.label} — {lvl.description}
              </option>
            ))}
          </select>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Saving...
              </>
            ) : (
              <>
                <Save className="h-4 w-4" />
                Save Changes
              </>
            )}
          </button>
        </div>
      </form>

      {/* Danger Zone: Delete Account */}
      <div className="rounded-2xl border border-rose-200 bg-rose-50/40 p-6 dark:border-rose-900/60 dark:bg-rose-950/20">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2 text-rose-700 dark:text-rose-400">
              <AlertTriangle className="h-4 w-4" />
              <h2 className="font-display text-base font-bold">Delete Personal Account</h2>
            </div>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
              Permanently deletes your account, uploaded resume versions, job descriptions, and
              analysis history. This action cannot be undone.
            </p>
          </div>
          {!showDeletePanel && (
            <button
              type="button"
              onClick={() => setShowDeletePanel(true)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-rose-300 bg-white px-4 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 dark:border-rose-800 dark:bg-slate-900 dark:text-rose-300"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Account
            </button>
          )}
        </div>

        {showDeletePanel && (
          <div className="mt-4 space-y-3 border-t border-rose-200 pt-4 dark:border-rose-900/60">
            <p className="text-xs font-medium text-rose-800 dark:text-rose-200">
              Type <code className="font-mono font-bold">DELETE</code> below to confirm permanent
              account deletion:
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="text"
                value={confirmText}
                onChange={(e) => setConfirmText(e.target.value)}
                placeholder="Type DELETE"
                className="rounded-xl border border-rose-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-rose-500 dark:border-rose-800 dark:bg-slate-950 dark:text-white"
              />
              <button
                type="button"
                disabled={confirmText !== 'DELETE' || deleteMutation.isPending}
                onClick={() => deleteMutation.mutate()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-rose-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {deleteMutation.isPending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Trash2 className="h-3.5 w-3.5" />
                )}
                Permanently Delete
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowDeletePanel(false);
                  setConfirmText('');
                }}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
