import React from 'react';
import { UploadCloud, Box, Sparkles, FolderOpen, Clock, ArrowRight } from 'lucide-react';
import { resolveAssetUrl } from '../services/api';

export default function Dashboard({
  user,
  projects = [],
  jobs = [],
  onNavigate,
  onOpenProject,
}) {
  const completedProjects = projects.filter((p) => p.latest_model?.glb_url);
  const totalModels = projects.reduce((acc, p) => acc + (p.model_count || (p.latest_model ? 1 : 0)), 0);

  return (
    <div className="space-y-8">
      {/* Luxury Editorial Hero */}
      <div className="studio-card relative overflow-hidden bg-gradient-to-br from-[#FFFFFF] via-[#FAF8F5] to-[#F1EBE1] p-8 sm:p-10">
        <div className="max-w-2xl space-y-4">
          <span className="inline-block rounded-full border border-[#D7D1C8] bg-white px-3.5 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-[#B4925A]">
            Universal Image-to-3D Atelier
          </span>
          <h1 className="font-editorial text-3xl font-medium tracking-tight text-[#111111] sm:text-4xl">
            Welcome back, {user?.name || 'Designer'}.
          </h1>
          <p className="text-sm leading-relaxed text-[#524E48]">
            Transform any fashion photograph, couture illustration, saree, lehenga, suit, or product image
            into an anatomically fitted 3D human avatar wearing design-preserved 3D garment geometry and PBR fabric textures.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <button
              type="button"
              onClick={() => onNavigate('create')}
              className="inline-flex items-center gap-2.5 rounded-full bg-[#111111] px-7 py-3.5 text-xs font-semibold uppercase tracking-widest text-white shadow-sm transition hover:bg-[#2E2E32]"
            >
              <UploadCloud className="h-4 w-4" />
              Upload Fashion Image & Create 3D Model
            </button>
            <button
              type="button"
              onClick={() => onNavigate('projects')}
              className="inline-flex items-center gap-2 rounded-full border border-[#CFC8BD] bg-white px-6 py-3.5 text-xs font-semibold uppercase tracking-widest text-[#111111] transition hover:bg-[#F3EFE9]"
            >
              Browse My Projects
            </button>
          </div>
        </div>
      </div>

      {/* Studio Statistics */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="studio-card p-5">
          <div className="flex items-center justify-between text-[#7B756D]">
            <span className="text-xs font-medium uppercase tracking-wider">Projects</span>
            <FolderOpen className="h-4 w-4 text-[#B4925A]" />
          </div>
          <p className="mt-2 font-editorial text-3xl font-medium text-[#111111]">{projects.length}</p>
        </div>
        <div className="studio-card p-5">
          <div className="flex items-center justify-between text-[#7B756D]">
            <span className="text-xs font-medium uppercase tracking-wider">3D Models</span>
            <Box className="h-4 w-4 text-[#B4925A]" />
          </div>
          <p className="mt-2 font-editorial text-3xl font-medium text-[#111111]">{totalModels}</p>
        </div>
        <div className="studio-card p-5">
          <div className="flex items-center justify-between text-[#7B756D]">
            <span className="text-xs font-medium uppercase tracking-wider">Completed Looks</span>
            <Sparkles className="h-4 w-4 text-[#B4925A]" />
          </div>
          <p className="mt-2 font-editorial text-3xl font-medium text-[#111111]">{completedProjects.length}</p>
        </div>
        <div className="studio-card p-5">
          <div className="flex items-center justify-between text-[#7B756D]">
            <span className="text-xs font-medium uppercase tracking-wider">Pipeline Runs</span>
            <Clock className="h-4 w-4 text-[#B4925A]" />
          </div>
          <p className="mt-2 font-editorial text-3xl font-medium text-[#111111]">{jobs.length}</p>
        </div>
      </div>

      {/* Recent Projects & Saved 3D Models */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="studio-card p-6 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-editorial text-xl font-medium text-[#111111]">Recent Projects & Saved 3D Models</h2>
            <button
              type="button"
              onClick={() => onNavigate('projects')}
              className="inline-flex items-center gap-1 text-xs font-medium text-[#111111] hover:underline"
            >
              View All <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          {projects.length === 0 ? (
            <div className="studio-panel p-8 text-center text-xs text-[#6B665F]">
              No projects created yet. Click <strong>Upload Fashion Image</strong> above to reconstruct your first 3D garment.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {projects.slice(0, 4).map((p) => (
                <div
                  key={p.id}
                  onClick={() => onOpenProject(p)}
                  className="studio-panel group flex cursor-pointer items-center gap-3.5 p-3 transition hover:border-[#111111]"
                >
                  <div className="h-20 w-16 shrink-0 overflow-hidden rounded-lg border border-[#E5E0D8] bg-white">
                    {p.latest_model?.preview_url || p.original_image_url ? (
                      <img
                        src={resolveAssetUrl(p.latest_model?.preview_url || p.original_image_url)}
                        alt={p.project_name}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center text-[#C9C2B8]">
                        <Box className="h-5 w-5" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-[#111111]">{p.project_name}</p>
                    <p className="truncate text-xs text-[#6B665F]">
                      {p.latest_analysis?.garment_category || 'Pending Analysis'}
                    </p>
                    <span className="mt-1 inline-block rounded-full bg-white px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-[#2E2E32]">
                      {p.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Generation History Feed */}
        <div className="studio-card p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-editorial text-xl font-medium text-[#111111]">Generation History</h2>
            <button
              type="button"
              onClick={() => onNavigate('history')}
              className="text-xs font-medium text-[#111111] hover:underline"
            >
              Details
            </button>
          </div>
          {jobs.length === 0 ? (
            <p className="text-xs text-[#6B665F]">Pipeline history will appear here after your first run.</p>
          ) : (
            <div className="space-y-2.5">
              {jobs.slice(0, 6).map((j) => (
                <div key={j.job_id} className="studio-panel flex items-center justify-between px-3 py-2.5 text-xs">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-[#111111]">{j.current_stage}</p>
                    <p className="text-[11px] text-[#7B756D] capitalize">{j.job_type} · {j.progress_percent}%</p>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      j.status === 'completed'
                        ? 'bg-emerald-100 text-emerald-800'
                        : j.status === 'failed'
                        ? 'bg-red-100 text-red-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {j.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
