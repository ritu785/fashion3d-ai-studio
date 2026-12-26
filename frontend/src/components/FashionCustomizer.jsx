import React, { useState, useEffect } from 'react';
import { Undo2, Redo2, RotateCcw, Save, SplitSquareHorizontal, Sliders } from 'lucide-react';
import { resolveAssetUrl } from '../services/api';

const FABRIC_OPTIONS = [
  'Silk / Satin',
  'Velvet',
  'Chiffon',
  'Georgette',
  'Organza',
  'Denim / Twill',
  'Cotton / Linen',
  'Wool',
  'Leather',
  'Crepe',
  'Net / Tulle',
];

const NECKLINE_OPTIONS = [
  'Round neck',
  'V-neck',
  'Square neck',
  'Sweetheart neckline',
  'Boat neck',
  'Halter neck',
  'High neck',
  'Off-shoulder',
  'One-shoulder',
];

const SLEEVE_OPTIONS = [
  'Sleeveless',
  'Cap sleeves',
  'Short sleeves',
  'Half sleeves',
  'Full sleeves',
  'Puff sleeves',
  'Bell sleeves',
  'Bishop sleeves',
  'Ruffle sleeves',
];

const LENGTH_OPTIONS = [
  'Waist-length',
  'Hip-length',
  'Mini / Short',
  'Knee-length / Midi',
  'Full-length / Floor-length',
];

const SILHOUETTE_OPTIONS = [
  'A-line',
  'Straight',
  'Fitted',
  'Flared',
  'Mermaid',
  'Ball gown',
  'Bodycon',
  'Oversized',
];

export default function FashionCustomizer({
  activeModel,
  originalModel,
  onApplyCustomization,
  isSaving,
}) {
  const initialState = () => {
    const attrs = activeModel?.garment_metadata?.attributes || {};
    const fab = activeModel?.garment_metadata?.fabric_estimates || {};
    const palette = activeModel?.garment_metadata?.color_palette || [];
    return {
      fabric_color: palette[0]?.hex || '',
      fabric_material: fab.primary_fabric || 'Silk / Satin',
      sleeve_length: attrs.sleeve_design || 'Short sleeves',
      neckline: attrs.neckline || 'Round neck',
      dress_length: attrs.garment_length || 'Full-length / Floor-length',
      waist_fitting: attrs.fitting || 'Fitted',
      silhouette: attrs.silhouette || 'A-line',
      embroidery: attrs.embroidery || 'Minimal / Clean Surface',
      prints: attrs.prints || 'Solid / Tone-on-Tone',
      decorative_elements: attrs.decorative_elements || 'Clean Minimalist Finish',
      lace: attrs.lace || 'None',
      buttons: attrs.buttons || 'None',
      accessories: attrs.accessories || 'None',
    };
  };

  const [history, setHistory] = useState([initialState()]);
  const [cursor, setCursor] = useState(0);
  const [showCompare, setShowCompare] = useState(false);

  useEffect(() => {
    const base = initialState();
    setHistory([base]);
    setCursor(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeModel?.model_id]);

  if (!activeModel) {
    return (
      <div className="studio-card p-10 text-center">
        <p className="font-editorial text-xl text-[#111111]">No Active 3D Model to Customize</p>
        <p className="mt-2 text-sm text-[#6B665F]">
          Generate a 3D fashion model first to unlock live fabric, color, silhouette, and detailing customization.
        </p>
      </div>
    );
  }

  const current = history[cursor] || initialState();

  const updateField = (key, val) => {
    const next = { ...current, [key]: val };
    const trimmed = history.slice(0, cursor + 1);
    setHistory([...trimmed, next]);
    setCursor(trimmed.length);
  };

  const canUndo = cursor > 0;
  const canRedo = cursor < history.length - 1;

  const handleReset = () => {
    const base = history[0];
    const trimmed = history.slice(0, cursor + 1);
    setHistory([...trimmed, base]);
    setCursor(trimmed.length);
  };

  return (
    <div className="space-y-6">
      <div className="studio-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E0D8] pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#111111] text-white">
              <Sliders className="h-4 w-4" />
            </div>
            <div>
              <h3 className="font-editorial text-xl font-medium text-[#111111]">
                Atelier Design Customizer
              </h3>
              <p className="text-xs text-[#6B665F]">
                Original Model v1 stays preserved. Saving creates Version {(activeModel.version || 1) + 1}.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!canUndo}
              onClick={() => setCursor((c) => Math.max(0, c - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D7D1C8] bg-white px-3 py-1.5 text-xs font-medium text-[#111111] disabled:opacity-40"
            >
              <Undo2 className="h-3.5 w-3.5" />
              Undo
            </button>
            <button
              type="button"
              disabled={!canRedo}
              onClick={() => setCursor((c) => Math.min(history.length - 1, c + 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D7D1C8] bg-white px-3 py-1.5 text-xs font-medium text-[#111111] disabled:opacity-40"
            >
              <Redo2 className="h-3.5 w-3.5" />
              Redo
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D7D1C8] bg-white px-3 py-1.5 text-xs font-medium text-[#111111] hover:bg-[#F3EFE9]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
            {originalModel && (
              <button
                type="button"
                onClick={() => setShowCompare((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  showCompare
                    ? 'border-[#111111] bg-[#111111] text-white'
                    : 'border-[#D7D1C8] bg-white text-[#111111]'
                }`}
              >
                <SplitSquareHorizontal className="h-3.5 w-3.5" />
                Before & After
              </button>
            )}
            <button
              type="button"
              disabled={isSaving}
              onClick={() => onApplyCustomization(activeModel.model_id, current)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#B4925A] px-4 py-2 text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#9E7D47] disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" />
              {isSaving ? 'Rebuilding 3D...' : 'Save Changes'}
            </button>
          </div>
        </div>

        {/* Controls Grid */}
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Fabric Color Tint
            </label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={current.fabric_color || '#8B1E2E'}
                onChange={(e) => updateField('fabric_color', e.target.value)}
                className="h-9 w-12 cursor-pointer rounded border border-[#D7D1C8] bg-white p-0.5"
              />
              <input
                type="text"
                value={current.fabric_color}
                placeholder="Preserve original"
                onChange={(e) => updateField('fabric_color', e.target.value)}
                className="flex-1 rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Fabric Material
            </label>
            <select
              value={current.fabric_material}
              onChange={(e) => updateField('fabric_material', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              {FABRIC_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Neckline Cut
            </label>
            <select
              value={current.neckline}
              onChange={(e) => updateField('neckline', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              {NECKLINE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Sleeve Length
            </label>
            <select
              value={current.sleeve_length}
              onChange={(e) => updateField('sleeve_length', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              {SLEEVE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Garment Length
            </label>
            <select
              value={current.dress_length}
              onChange={(e) => updateField('dress_length', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              {LENGTH_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Silhouette & Flare
            </label>
            <select
              value={current.silhouette}
              onChange={(e) => updateField('silhouette', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              {SILHOUETTE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Waist Fitting
            </label>
            <select
              value={current.waist_fitting}
              onChange={(e) => updateField('waist_fitting', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            >
              <option value="Bodycon / Tailored">Bodycon / Tailored</option>
              <option value="Fitted">Fitted</option>
              <option value="Flared / Draped">Flared / Draped</option>
              <option value="Oversized / Relaxed">Oversized / Relaxed</option>
            </select>
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Embroidery & Lace
            </label>
            <input
              type="text"
              value={current.embroidery}
              onChange={(e) => updateField('embroidery', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            />
          </div>

          <div className="studio-panel p-3.5 space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-[#5C5852]">
              Prints, Buttons & Accessories
            </label>
            <input
              type="text"
              value={current.decorative_elements}
              onChange={(e) => updateField('decorative_elements', e.target.value)}
              className="w-full rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-2 text-xs"
            />
          </div>
        </div>
      </div>

      {/* Before and After Comparison */}
      {showCompare && originalModel && (
        <div className="studio-card p-6">
          <h4 className="mb-4 text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
            Before & After 3D Render Comparison
          </h4>
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="studio-panel p-4 text-center">
              <span className="mb-2 inline-block rounded-full bg-white px-3 py-0.5 text-[11px] font-semibold text-[#111111]">
                Original Version (v{originalModel.version || 1})
              </span>
              {originalModel.preview_url && (
                <img
                  src={resolveAssetUrl(originalModel.preview_url)}
                  alt="Original 3D render"
                  className="mx-auto mt-2 h-80 object-contain"
                />
              )}
            </div>
            <div className="studio-panel p-4 text-center">
              <span className="mb-2 inline-block rounded-full bg-[#111111] px-3 py-0.5 text-[11px] font-semibold text-white">
                Current Version (v{activeModel.version || 1})
              </span>
              {activeModel.preview_url && (
                <img
                  src={resolveAssetUrl(activeModel.preview_url)}
                  alt="Customized 3D render"
                  className="mx-auto mt-2 h-80 object-contain"
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
