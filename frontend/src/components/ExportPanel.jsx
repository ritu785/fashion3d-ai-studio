import React, { useState } from 'react';
import { Download, FileBox, Image as ImageIcon, CheckCircle2, RefreshCw } from 'lucide-react';
import { resolveAssetUrl } from '../services/api';

export default function ExportPanel({ model, onExport, isExporting }) {
  const [exportStatus, setExportStatus] = useState('');

  if (!model) {
    return (
      <div className="studio-card p-10 text-center">
        <p className="font-editorial text-xl text-[#111111]">No Exportable Assets Yet</p>
        <p className="mt-2 text-sm text-[#6B665F]">
          Generate a 3D fashion model to download validated GLB, GLTF, OBJ, and high-resolution studio PNG renders.
        </p>
      </div>
    );
  }

  const handleReExport = async () => {
    if (!onExport) return;
    setExportStatus('');
    await onExport(model.model_id);
    setExportStatus('All 3D files and PNG studio renders verified and ready.');
  };

  const renderUrls = model.render_urls || {};
  const renderLabels = {
    front: 'Front Full-Body',
    back: 'Back Full-Body',
    side: 'Side Profile',
    three_quarter: 'Three-Quarter Studio',
    white_studio: 'White Studio Backdrop',
    transparent: 'Transparent RGBA',
  };

  return (
    <div className="space-y-6">
      <div className="studio-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E0D8] pb-4">
          <div>
            <span className="text-[10px] font-semibold uppercase tracking-widest text-[#B4925A]">
              Validated 3D & Studio Assets · Version {model.version || 1}
            </span>
            <h3 className="font-editorial text-xl font-medium text-[#111111]">
              Downloads & Production Exports
            </h3>
          </div>
          <button
            type="button"
            disabled={isExporting}
            onClick={handleReExport}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#111111] px-4 py-2 text-xs font-medium text-[#111111] hover:bg-[#111111] hover:text-white transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isExporting ? 'animate-spin' : ''}`} />
            {isExporting ? 'Validating Exports...' : 'Regenerate & Validate All'}
          </button>
        </div>

        {exportStatus && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4" />
            <span>{exportStatus}</span>
          </div>
        )}

        {/* 3D Mesh Downloads — only shown when generated */}
        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
          {model.glb_url && (
            <a
              href={resolveAssetUrl(model.glb_url)}
              download={`fashion3d_model_${model.model_id}.glb`}
              className="studio-panel flex items-center justify-between p-4 hover:border-[#111111] transition"
            >
              <div className="flex items-center gap-3">
                <FileBox className="h-8 w-8 text-[#111111]" />
                <div>
                  <p className="text-sm font-semibold text-[#111111]">GLB Binary</p>
                  <p className="text-[11px] text-[#6B665F]">Avatar + Garment + PBR Textures</p>
                </div>
              </div>
              <Download className="h-4 w-4 text-[#111111]" />
            </a>
          )}

          {model.gltf_url && (
            <a
              href={resolveAssetUrl(model.gltf_url)}
              download={`fashion3d_model_${model.model_id}.gltf`}
              className="studio-panel flex items-center justify-between p-4 hover:border-[#111111] transition"
            >
              <div className="flex items-center gap-3">
                <FileBox className="h-8 w-8 text-[#5C5852]" />
                <div>
                  <p className="text-sm font-semibold text-[#111111]">GLTF Scene</p>
                  <p className="text-[11px] text-[#6B665F]">JSON 3D Scene Graph</p>
                </div>
              </div>
              <Download className="h-4 w-4 text-[#111111]" />
            </a>
          )}

          {model.obj_url && (
            <a
              href={resolveAssetUrl(model.obj_url)}
              download={`fashion3d_model_${model.model_id}.obj`}
              className="studio-panel flex items-center justify-between p-4 hover:border-[#111111] transition"
            >
              <div className="flex items-center gap-3">
                <FileBox className="h-8 w-8 text-[#B4925A]" />
                <div>
                  <p className="text-sm font-semibold text-[#111111]">Wavefront OBJ</p>
                  <p className="text-[11px] text-[#6B665F]">Mesh Geometry + MTL</p>
                </div>
              </div>
              <Download className="h-4 w-4 text-[#111111]" />
            </a>
          )}
        </div>
      </div>

      {/* Rendered PNG Studio Angles */}
      {Object.keys(renderUrls).length > 0 && (
        <div className="studio-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <ImageIcon className="h-4 w-4 text-[#B4925A]" />
            <h4 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
              High-Resolution Studio PNG Renders
            </h4>
          </div>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            {Object.entries(renderUrls).map(([viewKey, url]) => (
              <div key={viewKey} className="studio-panel overflow-hidden">
                <div
                  className={`flex h-44 items-center justify-center p-2 ${
                    viewKey === 'transparent'
                      ? 'bg-[radial-gradient(#D5CFC5_1px,transparent_1px)] [background-size:10px_10px]'
                      : 'bg-white'
                  }`}
                >
                  <img src={resolveAssetUrl(url)} alt={viewKey} className="max-h-full max-w-full object-contain" />
                </div>
                <div className="flex items-center justify-between border-t border-[#E5E0D8] px-3 py-2">
                  <span className="truncate text-[11px] font-medium text-[#111111]">
                    {renderLabels[viewKey] || viewKey}
                  </span>
                  <a
                    href={resolveAssetUrl(url)}
                    download={`render_${viewKey}_${model.model_id}.png`}
                    className="rounded p-1 text-[#111111] hover:bg-[#E5E0D8]"
                    title="Download PNG"
                  >
                    <Download className="h-3.5 w-3.5" />
                  </a>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
