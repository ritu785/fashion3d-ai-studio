import React, { useState, useEffect } from 'react';
import { Edit3, Save, AlertTriangle, Check, Eye, Sparkles, UserCheck } from 'lucide-react';

export default function AnalysisPanel({ analysis, onSaveEdits, onGenerate3D, isGenerating }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (analysis) {
      setDraft({
        garment_category: analysis.garment_category || '',
        garment_name: analysis.garment_name || '',
        fashion_style: analysis.fashion_style || '',
        design_description: analysis.design_description || '',
        attributes: { ...(analysis.attributes || {}) },
        fabric_estimates: { ...(analysis.fabric_estimates || {}) },
      });
    }
  }, [analysis]);

  if (!analysis || !draft) {
    return (
      <div className="studio-card p-10 text-center">
        <p className="font-editorial text-xl text-[#111111]">No AI Fashion Analysis Yet</p>
        <p className="mt-2 text-sm text-[#6B665F]">
          Upload an image in <strong>Create 3D Model</strong> and click <strong>Analyze Fashion Image</strong> to generate the 20-point design report.
        </p>
      </div>
    );
  }

  const attrs = editing ? draft.attributes : analysis.attributes || {};
  const fabric = editing ? draft.fabric_estimates : analysis.fabric_estimates || {};
  const palette = analysis.color_palette || [];
  const conf = analysis.confidence_scores || {};
  const pose = analysis.pose_data || {};

  const handleSave = async () => {
    if (!onSaveEdits) return;
    setSaving(true);
    try {
      await onSaveEdits(analysis.analysis_id, draft);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  };

  const reportFields = [
    { key: 'neckline', label: '7. Neckline' },
    { key: 'sleeve_design', label: '8. Sleeve Design' },
    { key: 'silhouette', label: '9. Silhouette' },
    { key: 'garment_length', label: '10. Garment Length' },
    { key: 'waist_design', label: '11. Waist Design' },
    { key: 'fitting', label: '12. Fitting' },
    { key: 'embroidery', label: '13. Embroidery' },
    { key: 'prints', label: '14. Prints' },
    { key: 'patterns', label: '15. Patterns' },
    { key: 'decorative_elements', label: '16. Decorative Elements' },
    { key: 'accessories', label: '17. Accessories' },
    { key: 'construction_details', label: '18. Construction Details' },
  ];

  return (
    <div className="space-y-6">
      {/* Header Summary Card */}
      <div className="studio-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-[#111111] px-3 py-0.5 text-[11px] font-medium uppercase tracking-wider text-white">
                {analysis.garment_category}
              </span>
              <span className="text-xs font-medium text-[#B4925A]">{analysis.fashion_style}</span>
            </div>
            <h2 className="font-editorial text-2xl font-medium text-[#111111]">
              {editing ? (
                <input
                  value={draft.garment_name}
                  onChange={(e) => setDraft({ ...draft, garment_name: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-[#D7D1C8] px-3 py-1 font-sans text-lg"
                />
              ) : (
                analysis.garment_name
              )}
            </h2>
            <p className="max-w-3xl text-sm leading-relaxed text-[#524E48]">
              {analysis.design_description}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {!editing ? (
              <button
                type="button"
                onClick={() => setEditing(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D7D1C8] bg-white px-4 py-2 text-xs font-medium text-[#111111] hover:bg-[#F3EFE9]"
              >
                <Edit3 className="h-3.5 w-3.5" />
                Edit Attributes
              </button>
            ) : (
              <button
                type="button"
                onClick={handleSave}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#111111] px-4 py-2 text-xs font-medium text-white hover:bg-[#2E2E32]"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? 'Saving...' : 'Save Changes'}
              </button>
            )}
            {onGenerate3D && (
              <button
                type="button"
                onClick={() => onGenerate3D(analysis)}
                disabled={isGenerating}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#B4925A] px-5 py-2 text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#9E7D47] disabled:opacity-60"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {isGenerating ? 'Reconstructing...' : 'Reconstruct 3D Model'}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Limitations & Additional Reference Recommendations */}
      {((analysis.limitations && analysis.limitations.length > 0) ||
        (analysis.recommended_references && analysis.recommended_references.length > 0)) && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
          <div className="flex items-center gap-2 font-semibold uppercase tracking-wider text-amber-900">
            <AlertTriangle className="h-4 w-4" />
            Reconstruction Notes & Reference Recommendations
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {(analysis.limitations || []).map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
          {analysis.recommended_references?.length > 0 && (
            <div className="mt-2 border-t border-amber-200/70 pt-2">
              <span className="font-semibold">Recommended additional images: </span>
              {analysis.recommended_references.join(' · ')}
            </div>
          )}
        </div>
      )}

      {/* Color Palette & Person/Pose Detection */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="studio-card p-5">
          <h3 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
            6. Extracted Color Palette
          </h3>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
            {palette.map((c, idx) => (
              <div
                key={c.hex + idx}
                className="flex items-center gap-3 rounded-xl border border-[#E5E0D8] bg-[#FAF8F5] p-2.5"
              >
                <div
                  className="h-9 w-9 shrink-0 rounded-lg border border-black/10 shadow-inner"
                  style={{ backgroundColor: c.hex }}
                />
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-[#111111]">{c.name}</p>
                  <p className="text-[11px] text-[#6B665F]">
                    {c.hex} · {c.percentage}%
                  </p>
                  <span className="text-[10px] uppercase tracking-wider text-[#B4925A]">{c.role}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="studio-card p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
              Person Detection & Pose Estimation
            </h3>
            <UserCheck className="h-4 w-4 text-[#B4925A]" />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div className="studio-panel p-3">
              <span className="text-[#7B756D]">Human Presence</span>
              <p className="mt-0.5 font-semibold text-[#111111]">
                {pose.human_present ? `Yes (${pose.num_people || 1} person)` : 'Garment-Only / Mannequin'}
              </p>
            </div>
            <div className="studio-panel p-3">
              <span className="text-[#7B756D]">Orientation</span>
              <p className="mt-0.5 font-semibold capitalize text-[#111111]">{pose.orientation || 'front'}</p>
            </div>
            <div className="studio-panel p-3">
              <span className="text-[#7B756D]">Framing</span>
              <p className="mt-0.5 font-semibold capitalize text-[#111111]">
                {(pose.body_framing || 'full_body').replace('_', ' ')}
              </p>
            </div>
            <div className="studio-panel p-3">
              <span className="text-[#7B756D]">Detected Pose</span>
              <p className="mt-0.5 font-semibold capitalize text-[#111111]">
                {(pose.pose_label || 'standing').replace('_', ' ')}
              </p>
            </div>
            <div className="studio-panel p-3 col-span-2">
              <span className="text-[#7B756D]">Visible Regions</span>
              <p className="mt-0.5 truncate font-medium text-[#111111]">
                {(pose.visible_regions || []).slice(0, 6).join(', ') || 'Upper & lower garment'}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Fabric & Design Attributes Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Fabric Estimation */}
        <div className="studio-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
              5. Fabric Estimation (AI Estimate)
            </h3>
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between border-b border-[#EFECE6] pb-1.5">
              <span className="text-[#6B665F]">Primary Fabric</span>
              {editing ? (
                <input
                  value={fabric.primary_fabric || ''}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      fabric_estimates: { ...draft.fabric_estimates, primary_fabric: e.target.value },
                    })
                  }
                  className="w-40 rounded border border-[#D7D1C8] px-2 py-0.5 text-right"
                />
              ) : (
                <span className="font-semibold text-[#111111]">{fabric.primary_fabric}</span>
              )}
            </div>
            <div className="flex justify-between border-b border-[#EFECE6] pb-1.5">
              <span className="text-[#6B665F]">Thickness / Weight</span>
              <span className="font-medium text-[#111111]">{fabric.thickness} · {fabric.fabric_weight}</span>
            </div>
            <div className="flex justify-between border-b border-[#EFECE6] pb-1.5">
              <span className="text-[#6B665F]">Transparency</span>
              <span className="font-medium text-[#111111]">{fabric.transparency}</span>
            </div>
            <div className="flex justify-between border-b border-[#EFECE6] pb-1.5">
              <span className="text-[#6B665F]">Shine / Roughness</span>
              <span className="font-medium text-[#111111]">{fabric.shine} / {fabric.roughness}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#6B665F]">Draping Behavior</span>
              <span className="font-medium text-[#111111]">{fabric.draping_behavior}</span>
            </div>
          </div>

          <div className="pt-2">
            <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#6B665F]">
              19. Confidence Scores
            </h4>
            <div className="space-y-2">
              {Object.entries(conf).map(([k, v]) => (
                <div key={k} className="space-y-0.5">
                  <div className="flex justify-between text-[11px]">
                    <span className="capitalize text-[#5C5852]">{k.replace(/_/g, ' ')}</span>
                    <span className="font-semibold text-[#111111]">{Math.round(Number(v) * 100)}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#EFECE6]">
                    <div
                      className="h-full bg-[#111111]"
                      style={{ width: `${Math.round(Number(v) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Detailed Garment Attributes (Editable) */}
        <div className="studio-card p-5 lg:col-span-2">
          <h3 className="mb-4 text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
            Garment Design Attributes {editing && <span className="text-[#B4925A]">(Editing Enabled)</span>}
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {reportFields.map((f) => (
              <div key={f.key} className="studio-panel p-3">
                <span className="block text-[11px] text-[#7B756D]">{f.label}</span>
                {editing ? (
                  <input
                    value={attrs[f.key] || ''}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        attributes: { ...draft.attributes, [f.key]: e.target.value },
                      })
                    }
                    className="mt-1 w-full rounded-md border border-[#D7D1C8] bg-white px-2.5 py-1 text-xs text-[#111111]"
                  />
                ) : (
                  <p className="mt-0.5 text-xs font-semibold text-[#111111]">{attrs[f.key] || 'Not detected'}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Visually Observed vs AI-Estimated Separation */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="studio-card p-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-emerald-800">
            <Eye className="h-4 w-4" />
            Visually Observed Details
          </div>
          <ul className="mt-3 space-y-2 text-xs text-[#2E2E32]">
            {(analysis.observed_details || []).map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="studio-card p-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[#B4925A]">
            <Sparkles className="h-4 w-4" />
            20. AI-Estimated / Missing Details
          </div>
          <ul className="mt-3 space-y-2 text-xs text-[#2E2E32]">
            {(analysis.estimated_details || []).map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#B4925A]" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
