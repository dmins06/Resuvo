import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Database,
  FileCheck2,
  Layers,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  Zap,
} from 'lucide-react';
import { BrandLogo } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../hooks/useTheme';
import { CAREER_LEVELS } from '../utils/format';

export function LandingPage() {
  const { isAuthenticated, isAdmin } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-950/85">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/">
            <BrandLogo />
          </Link>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {isAuthenticated ? (
              <Link
                to={isAdmin ? '/admin' : '/dashboard'}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700"
              >
                Open Workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white dark:border-slate-800/80 dark:bg-slate-900/40">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:border-indigo-800/70 dark:bg-indigo-950/60 dark:text-indigo-300">
                <Database className="h-3.5 w-3.5" />
                Powered by ESCO Open Data &amp; Career-Adaptive Scoring
              </div>

              <h1 className="font-display mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:leading-[1.12] dark:text-white">
                Evaluate your resume against real ATS criteria — with{' '}
                <span className="bg-gradient-to-r from-indigo-600 to-emerald-500 bg-clip-text text-transparent dark:from-indigo-400 dark:to-emerald-400">
                  verifiable evidence
                </span>
                .
              </h1>

              <p className="mt-5 max-w-2xl text-lg leading-relaxed text-slate-600 dark:text-slate-300">
                Resuvo parses PDF and DOCX resumes, benchmarks them against career-level scoring
                profiles and standardized ESCO skill taxonomies, and delivers prioritized,
                evidence-backed recommendations instead of black-box guesses.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3.5">
                <Link
                  to={isAuthenticated ? '/scan/quick' : '/register'}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
                >
                  <Zap className="h-4 w-4" />
                  {isAuthenticated ? 'Run Quick Scan' : 'Create Free Account'}
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
                >
                  Sign In to Workspace
                </Link>
              </div>

              {/* Demo Accounts Hint */}
              <div className="mt-8 rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-900/80">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Demo Environment Credentials
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-700 dark:text-slate-300">
                  <div>
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                      Candidate:
                    </span>{' '}
                    <code className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono dark:bg-slate-800">
                      candidate@resuvo.demo
                    </code>
                  </div>
                  <div>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                      Admin:
                    </span>{' '}
                    <code className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono dark:bg-slate-800">
                      admin@resuvo.demo
                    </code>
                  </div>
                  <Link
                    to="/login"
                    className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    One-click fill on Sign In &rarr;
                  </Link>
                </div>
              </div>
            </div>

            {/* Right Architectural Summary Card */}
            <div className="lg:col-span-5">
              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between border-b border-slate-200 pb-4 dark:border-slate-800">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Scoring Architecture
                    </p>
                    <h2 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                      Transparent Evaluation Pipeline
                    </h2>
                  </div>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-semibold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                    Explainable AI
                  </span>
                </div>

                <ul className="mt-5 space-y-4">
                  <li className="flex gap-3">
                    <FileCheck2 className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600 dark:text-indigo-400" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900 dark:text-white">
                        Deterministic Parsing &amp; Versioning
                      </p>
                      <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                        Extracts sections, bullets, quantified impact, and layout warnings across
                        every uploaded PDF or DOCX revision.
                      </p>
                    </div>
                  </li>
                  <li className="flex gap-3">
                    <Layers className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900 dark:text-white">
                        Versioned Scoring Profiles
                      </p>
                      <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                        Weights always sum to 1.00 per career level and scan mode, preserving
                        historical profile versions for auditability.
                      </p>
                    </div>
                  </li>
                  <li className="flex gap-3">
                    <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-amber-600 dark:text-amber-400" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900 dark:text-white">
                        Evidence-Cited Recommendations
                      </p>
                      <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                        Every suggestion links directly to an observed issue, criterion, and
                        concrete resume evidence.
                      </p>
                    </div>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Quick Scan vs Deep Scan */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Two Evaluation Modes
          </p>
          <h2 className="font-display mt-1 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
            Quick Scan vs. Deep Scan
          </h2>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
            Choose standalone ATS structural &amp; career readiness checks, or run full job
            description alignment with semantic matching.
          </p>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
              <Zap className="h-5 w-5" />
            </div>
            <h3 className="font-display mt-4 text-xl font-bold text-slate-900 dark:text-white">
              Quick Scan (Resume-Only ATS Audit)
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
              Evaluate formatting integrity, section completeness, quantified achievements, action
              verbs, and ESCO-normalized technical skills without needing a target job posting.
            </p>
            <ul className="mt-4 space-y-2 text-xs text-slate-700 dark:text-slate-300">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Parse quality &amp; ATS readability diagnostics
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Career-level weighted rubric breakdown
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Prioritized High / Medium / Low improvements
              </li>
            </ul>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/70 dark:text-emerald-400">
              <Target className="h-5 w-5" />
            </div>
            <h3 className="font-display mt-4 text-xl font-bold text-slate-900 dark:text-white">
              Deep Scan (Resume vs. Job Description)
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
              Compare your resume version directly against a saved or pasted Job Description to
              measure keyword coverage, semantic similarity, and experience fit.
            </p>
            <ul className="mt-4 space-y-2 text-xs text-slate-700 dark:text-slate-300">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Matched vs. missing skill gap chips (ESCO-grounded)
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Keyword match, semantic similarity &amp; experience scores
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Tailored gap-closing recommendations for the role
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* 5 Career Levels */}
      <section className="border-y border-slate-200/80 bg-white py-16 dark:border-slate-800/80 dark:bg-slate-900/40">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                Career-Adaptive Evaluation
              </p>
              <h2 className="font-display mt-1 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
                5 Career Levels, Calibrated Rubrics
              </h2>
            </div>
            <div className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
              <Award className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              Weights configured &amp; versioned by Admins
            </div>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {CAREER_LEVELS.map((lvl, idx) => (
              <div
                key={lvl.value}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                    0{idx + 1}
                  </span>
                  <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700 shadow-2xs dark:bg-slate-800 dark:text-slate-200">
                    {lvl.value}
                  </span>
                </div>
                <h3 className="font-display mt-3 text-base font-bold text-slate-900 dark:text-white">
                  {lvl.label}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                  {lvl.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ESCO Open Data Badge Section */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col items-start justify-between gap-6 rounded-3xl border border-indigo-200/80 bg-gradient-to-br from-indigo-50 via-white to-emerald-50 p-8 md:flex-row md:items-center dark:border-indigo-900/60 dark:from-indigo-950/40 dark:via-slate-900 dark:to-emerald-950/30">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-semibold text-emerald-700 shadow-2xs dark:bg-slate-900 dark:text-emerald-300">
              <ShieldCheck className="h-4 w-4" />
              ESCO Open Data Integration
            </div>
            <h2 className="font-display mt-3 text-xl font-bold text-slate-900 sm:text-2xl dark:text-white">
              Standardized Skill Taxonomy &amp; Provenance Tracking
            </h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Every analysis records the exact scoring profile version, AI provider, and ESCO open
              data dataset version used, ensuring reproducible and auditable evaluations.
            </p>
          </div>
          <Link
            to={isAuthenticated ? '/dashboard' : '/register'}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100"
          >
            Start Evaluating
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
