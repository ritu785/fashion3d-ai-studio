import React from 'react';
import { CheckCircle2, Circle, Loader2, XCircle, RotateCcw, Ban } from 'lucide-react';

const STAGES = [
  { id: 1, label: 'Uploading image' },
  { id: 2, label: 'Validating image' },
  { id: 3, label: 'Analyzing fashion design' },
  { id: 4, label: 'Detecting clothing' },
  { id: 5, label: 'Extracting garment details' },
  { id: 6, label: 'Reconstructing avatar' },
  { id: 7, label: 'Generating garment geometry' },
  { id: 8, label: 'Creating fabric textures' },
  { id: 9, label: 'Fitting the outfit' },
  { id: 10, label: 'Rendering 3D model' },
  { id: 11, label: 'Optimizing geometry' },
  { id: 12, label: 'Preparing downloads' },
];

export default function ProgressTracker({ job, onCancel, onRetry }) {
  if (!job) return null;

  const currentIndex = job.stage_index || 0;
  const progress = job.progress_percent || 0;
  const status = job.status || 'queued';

  return (
    <div className="studio-card p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-[#B4925A]">
            Live AI Reconstruction Pipeline
          </span>
          <h3 className="font-editorial text-xl font-medium text-[#111111]">
            {status === 'completed'
              ? '3D Fashion Model Ready'
              : status === 'failed'
              ? 'Pipeline Encountered an Error'
              : status === 'cancelled'
              ? 'Generation Cancelled'
              : job.current_stage || 'Initializing...'}
          </h3>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full bg-[#F3EFE9] px-3 py-1 text-xs font-semibold text-[#111111]">
            {progress}%
          </span>
          {(status === 'queued' || status === 'processing') && onCancel && (
            <button
              type="button"
              onClick={() => onCancel(job.job_id)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D7D1C8] px-3 py-1.5 text-xs font-medium text-[#2E2E32] hover:bg-[#F3EFE9]"
            >
              <Ban className="h-3.5 w-3.5" />
              Cancel
            </button>
          )}
          {(status === 'failed' || status === 'cancelled') && onRetry && (
            <button
              type="button"
              onClick={() => onRetry(job.job_id)}
              className="inline-flex items-center gap-1 rounded-lg bg-[#111111] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#2E2E32]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Retry
            </button>
          )}
        </div>
      </div>

      {/* Real backend progress bar */}
      <div className="h-2 w-full overflow-hidden rounded-full bg-[#EAE5DC]">
        <div
          className={`h-full transition-all duration-300 ${
            status === 'failed' ? 'bg-red-600' : status === 'completed' ? 'bg-emerald-700' : 'bg-[#111111]'
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>

      {job.error_message && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{job.error_message}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {STAGES.map((st) => {
          const isDone = status === 'completed' || currentIndex > st.id || (currentIndex === st.id && progress === 100);
          const isActive = !isDone && currentIndex === st.id && (status === 'processing' || status === 'queued');

          return (
            <div
              key={st.id}
              className={`flex items-center gap-2.5 rounded-xl border px-3 py-2 text-xs transition ${
                isDone
                  ? 'border-emerald-200 bg-emerald-50/50 text-[#111111]'
                  : isActive
                  ? 'border-[#111111] bg-[#FAF8F5] font-medium text-[#111111]'
                  : 'border-[#EDE9E1] bg-white text-[#8E877E]'
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
              ) : isActive ? (
                <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#111111]" />
              ) : (
                <Circle className="h-3.5 w-3.5 shrink-0 text-[#C9C2B8]" />
              )}
              <span className="truncate">
                {st.id}. {st.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
