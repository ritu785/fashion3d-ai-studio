import React from 'react';
import { Cpu, ShieldCheck, LogOut, CheckCircle2, AlertCircle } from 'lucide-react';

export default function Settings({ user, capabilities, onLogout }) {
  const active = capabilities?.active_pipeline || {};
  const hw = capabilities?.hardware || {};
  const optional = capabilities?.optional_integrations || {};

  return (
    <div className="space-y-6">
      <div>
        <span className="text-[11px] font-semibold uppercase tracking-widest text-[#B4925A]">
          System & Account Configuration
        </span>
        <h1 className="font-editorial text-3xl font-medium text-[#111111]">Settings</h1>
      </div>

      {/* Account Card */}
      <div className="studio-card flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-[#111111] text-white font-editorial text-xl">
            {(user?.name || 'D')[0].toUpperCase()}
          </div>
          <div>
            <h3 className="text-base font-semibold text-[#111111]">{user?.name}</h3>
            <p className="text-xs text-[#6B665F]">{user?.email}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="inline-flex items-center gap-2 rounded-xl border border-[#D7D1C8] px-4 py-2 text-xs font-medium text-[#111111] hover:bg-[#F3EFE9]"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>

      {/* Active AI & Hardware Stack */}
      <div className="studio-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-[#B4925A]" />
          <h3 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
            Active AI Pipeline & Hardware Runtime
          </h3>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div className="studio-panel p-3.5">
            <span className="text-[#7B756D]">Execution Device</span>
            <p className="mt-1 font-semibold uppercase text-[#111111]">{hw.execution_device || 'cpu'}</p>
          </div>
          <div className="studio-panel p-3.5">
            <span className="text-[#7B756D]">Segmentation Engine</span>
            <p className="mt-1 font-semibold text-[#111111]">{active.segmentation || 'rembg_grabcut'}</p>
          </div>
          <div className="studio-panel p-3.5">
            <span className="text-[#7B756D]">Pose Estimation</span>
            <p className="mt-1 font-semibold text-[#111111]">{active.pose_estimation || 'cv_landmark'}</p>
          </div>
          <div className="studio-panel p-3.5">
            <span className="text-[#7B756D]">3D Garment Engine</span>
            <p className="mt-1 font-semibold text-[#111111]">{active.reconstruction || 'silhouette_drape_3d'}</p>
          </div>
        </div>
      </div>

      {/* Modular Optional GPU/Licensed Integrations */}
      <div className="studio-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-[#B4925A]" />
          <h3 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
            Optional GPU & Licensed Model Adapters
          </h3>
        </div>
        <div className="space-y-2.5">
          {Object.entries(optional).map(([key, info]) => (
            <div key={key} className="studio-panel flex flex-wrap items-center justify-between gap-2 p-3.5 text-xs">
              <div>
                <p className="font-semibold uppercase text-[#111111]">{key.replace(/_/g, ' ')}</p>
                <p className="text-[#6B665F]">{info.requirement}</p>
              </div>
              {info.ready ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 font-medium text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Connected
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 font-medium text-[#6B665F] border border-[#E5E0D8]">
                  <AlertCircle className="h-3.5 w-3.5" /> Not Configured (Using Local Engine)
                </span>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
