import {
  AnalysisStatus,
  CareerLevel,
  RecommendationPriority,
  ScanType,
} from '../types/api';

export const CAREER_LEVELS: { value: CareerLevel; label: string; description: string }[] = [
  {
    value: CareerLevel.INTERN,
    label: 'Intern',
    description: 'Emphasizes coursework, academic projects, potential, and foundational skills.',
  },
  {
    value: CareerLevel.FRESHER,
    label: 'Fresher',
    description: 'Prioritizes internships, capstone projects, certifications, and core stack readiness.',
  },
  {
    value: CareerLevel.JUNIOR,
    label: 'Junior',
    description: 'Balances practical experience (1–2 yrs), deliverable clarity, and technical depth.',
  },
  {
    value: CareerLevel.MIDDLE,
    label: 'Middle',
    description: 'Weights ownership, measurable impact, system execution, and domain keyword fit.',
  },
  {
    value: CareerLevel.SENIOR,
    label: 'Senior',
    description: 'Focuses heavily on architectural leadership, quantified scale, mentoring, and strategy.',
  },
];

export function formatCareerLevel(level: CareerLevel | string | null | undefined): string {
  if (!level) return '—';
  const found = CAREER_LEVELS.find((l) => l.value === level);
  return found ? found.label : level;
}

export function formatScanType(type: ScanType | string | null | undefined): string {
  if (type === ScanType.QUICK_SCAN) return 'Quick Scan';
  if (type === ScanType.DEEP_SCAN) return 'Deep Scan';
  return type || '—';
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
  }).format(date);
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatScore(score: number | null | undefined): string {
  if (score === null || score === undefined) return '—';
  return `${Math.round(score)}`;
}

export function getScoreColorClass(score: number | null | undefined): string {
  if (score === null || score === undefined) {
    return 'text-slate-500 dark:text-slate-400';
  }
  if (score >= 80) return 'text-emerald-600 dark:text-emerald-400';
  if (score >= 60) return 'text-indigo-600 dark:text-indigo-400';
  if (score >= 40) return 'text-amber-600 dark:text-amber-400';
  return 'text-rose-600 dark:text-rose-400';
}

export function getScoreBadgeClasses(score: number | null | undefined): string {
  if (score === null || score === undefined) {
    return 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
  }
  if (score >= 80) {
    return 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70';
  }
  if (score >= 60) {
    return 'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800/70';
  }
  if (score >= 40) {
    return 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70';
  }
  return 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70';
}

export function getStatusBadgeClasses(status: AnalysisStatus | string): string {
  switch (status) {
    case AnalysisStatus.COMPLETED:
      return 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70';
    case AnalysisStatus.PROCESSING:
      return 'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800/70';
    case AnalysisStatus.PENDING:
      return 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70';
    case AnalysisStatus.FAILED:
      return 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70';
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
  }
}

export function getPriorityBadgeClasses(priority: RecommendationPriority | string): string {
  switch (priority) {
    case RecommendationPriority.HIGH:
      return 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70';
    case RecommendationPriority.MEDIUM:
      return 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70';
    case RecommendationPriority.LOW:
      return 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
  }
}
