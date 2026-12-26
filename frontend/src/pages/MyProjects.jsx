import React, { useState } from 'react';
import { FolderPlus, Edit2, Copy, Trash2, ExternalLink, Download, Check, X } from 'lucide-react';
import { resolveAssetUrl } from '../services/api';

export default function MyProjects({
  projects = [],
  onCreateProject,
  onRenameProject,
  onDuplicateProject,
  onDeleteProject,
  onOpenProject,
}) {
  const [newName, setNewName] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editValue, setEditValue] = useState('');

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await onCreateProject(newName.trim());
    setNewName('');
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-[#B4925A]">
            Atelier Archive
          </span>
          <h1 className="font-editorial text-3xl font-medium text-[#111111]">My Projects</h1>
        </div>

        <form onSubmit={handleCreate} className="flex items-center gap-2">
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="New project name..."
            className="rounded-xl border border-[#D7D1C8] bg-white px-3.5 py-2 text-xs text-[#111111]"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#111111] px-4 py-2 text-xs font-medium text-white hover:bg-[#2E2E32]"
          >
            <FolderPlus className="h-3.5 w-3.5" />
            Create Project
          </button>
        </form>
      </div>

      {projects.length === 0 ? (
        <div className="studio-card p-12 text-center text-sm text-[#6B665F]">
          Your studio archive is empty. Create a project or upload a fashion image to get started.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <div key={p.id} className="studio-card flex flex-col overflow-hidden">
              <div className="relative h-52 bg-[#F3EFE9]">
                {p.latest_model?.preview_url || p.original_image_url ? (
                  <img
                    src={resolveAssetUrl(p.latest_model?.preview_url || p.original_image_url)}
                    alt={p.project_name}
                    className="h-full w-full object-contain p-2"
                  />
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-[#8E877E]">
                    No Image Uploaded Yet
                  </div>
                )}
                <span className="absolute right-3 top-3 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#111111] shadow-sm">
                  {p.status}
                </span>
              </div>

              <div className="flex flex-1 flex-col justify-between p-4 space-y-3">
                <div>
                  {editingId === p.id ? (
                    <div className="flex items-center gap-1.5">
                      <input
                        value={editValue}
                        onChange={(e) => setEditValue(e.target.value)}
                        className="flex-1 rounded-lg border border-[#111111] px-2 py-1 text-sm"
                      />
                      <button
                        type="button"
                        onClick={async () => {
                          await onRenameProject(p.id, editValue);
                          setEditingId(null);
                        }}
                        className="rounded-lg bg-[#111111] p-1.5 text-white"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded-lg border border-[#D7D1C8] p-1.5"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : (
                    <h3 className="truncate font-editorial text-lg font-medium text-[#111111]">
                      {p.project_name}
                    </h3>
                  )}
                  <p className="mt-0.5 text-xs text-[#6B665F]">
                    {p.latest_analysis?.garment_name || p.latest_analysis?.garment_category || 'Awaiting AI analysis'}
                  </p>
                  <p className="mt-1 text-[11px] text-[#8E877E]">
                    Created {p.created_at ? new Date(p.created_at).toLocaleDateString() : '—'} ·{' '}
                    {p.model_count || 0} 3D version(s)
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#EFECE6] pt-3">
                  <button
                    type="button"
                    onClick={() => onOpenProject(p)}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#111111] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#2E2E32]"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Reopen
                  </button>

                  <div className="flex items-center gap-1">
                    {p.latest_model?.glb_url && (
                      <a
                        href={resolveAssetUrl(p.latest_model.glb_url)}
                        download={`${p.project_name}.glb`}
                        title="Download GLB"
                        className="rounded-lg border border-[#D7D1C8] p-1.5 text-[#111111] hover:bg-[#F3EFE9]"
                      >
                        <Download className="h-3.5 w-3.5" />
                      </a>
                    )}
                    <button
                      type="button"
                      title="Rename"
                      onClick={() => {
                        setEditingId(p.id);
                        setEditValue(p.project_name);
                      }}
                      className="rounded-lg border border-[#D7D1C8] p-1.5 text-[#111111] hover:bg-[#F3EFE9]"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Duplicate"
                      onClick={() => onDuplicateProject(p.id)}
                      className="rounded-lg border border-[#D7D1C8] p-1.5 text-[#111111] hover:bg-[#F3EFE9]"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Delete"
                      onClick={() => onDeleteProject(p.id)}
                      className="rounded-lg border border-red-200 p-1.5 text-red-700 hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
