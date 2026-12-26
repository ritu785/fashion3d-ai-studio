import React, { useState, useEffect } from 'react';
import { User, Sparkles } from 'lucide-react';

const AVATAR_TYPES = [
  { id: 'feminine', label: 'Feminine Avatar' },
  { id: 'masculine', label: 'Masculine Avatar' },
  { id: 'child', label: 'Child-Sized Avatar' },
  { id: 'mannequin', label: 'Neutral Mannequin' },
];

const PROPORTIONS = [
  { id: 'slim', label: 'Slim' },
  { id: 'average', label: 'Average' },
  { id: 'athletic', label: 'Athletic' },
  { id: 'curvy', label: 'Curvy' },
  { id: 'plus_size', label: 'Plus-Size' },
];

const POSES = [
  { id: 'standing', label: 'Straight Standing' },
  { id: 'runway', label: 'Fashion Runway' },
  { id: 'walking', label: 'Walking Pose' },
  { id: 'side', label: 'Side Pose' },
  { id: 'three_quarter', label: 'Three-Quarter Pose' },
  { id: 'editorial', label: 'Editorial Pose' },
  { id: 'neutral', label: 'Neutral Pose' },
  { id: 'image_matched', label: 'Match Uploaded Photo' },
];

const HAIRSTYLES = [
  { id: 'sleek_bun', label: 'Sleek Atelier Bun' },
  { id: 'flowing_waves', label: 'Flowing Waves' },
  { id: 'classic_bob', label: 'Classic Bob' },
  { id: 'short_crop', label: 'Tailored Short Crop' },
  { id: 'none', label: 'No Hair / Mannequin Head' },
];

const SKIN_TONES = ['#F3D4C0', '#E8BC9F', '#D8A98A', '#B87E5B', '#8C583A', '#5C3826'];

export default function AvatarControls({
  config,
  onChange,
  onApplyToModel,
  hasActiveModel,
  isUpdating,
}) {
  const [local, setLocal] = useState(
    config || {
      avatar_type: 'feminine',
      body_proportions: 'average',
      pose: 'standing',
      hairstyle: 'sleek_bun',
      skin_tone: '#D8A98A',
    }
  );

  useEffect(() => {
    if (config) setLocal(config);
  }, [config]);

  const updateField = (k, v) => {
    const next = { ...local, [k]: v };
    setLocal(next);
    if (onChange) onChange(next);
  };

  return (
    <div className="studio-card p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E0D8] pb-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#111111] text-white">
            <User className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-editorial text-xl font-medium text-[#111111]">
              Virtual Fashion Model
            </h3>
            <p className="text-xs text-[#6B665F]">
              Configure avatar anatomy, pose, and styling without altering the reconstructed garment design.
            </p>
          </div>
        </div>
        {hasActiveModel && onApplyToModel && (
          <button
            type="button"
            disabled={isUpdating}
            onClick={() => onApplyToModel(local)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#111111] px-4 py-2 text-xs font-medium text-white hover:bg-[#2E2E32] disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {isUpdating ? 'Fitting Outfit...' : 'Fit Outfit to Avatar'}
          </button>
        )}
      </div>

      {/* Avatar Type */}
      <div className="space-y-2">
        <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
          Avatar Form
        </label>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          {AVATAR_TYPES.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => updateField('avatar_type', t.id)}
              className={`rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition ${
                local.avatar_type === t.id
                  ? 'border-[#111111] bg-[#111111] text-white'
                  : 'border-[#E5E0D8] bg-[#FAF8F5] text-[#2E2E32] hover:border-[#111111]'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Body Proportions */}
      <div className="space-y-2">
        <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
          Visual Body Proportions
        </label>
        <div className="flex flex-wrap gap-2">
          {PROPORTIONS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => updateField('body_proportions', p.id)}
              className={`rounded-full border px-4 py-1.5 text-xs font-medium transition ${
                local.body_proportions === p.id
                  ? 'border-[#111111] bg-[#111111] text-white'
                  : 'border-[#E5E0D8] bg-white text-[#2E2E32] hover:bg-[#F3EFE9]'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {/* Pose */}
      <div className="space-y-2">
        <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
          Runway & Editorial Pose
        </label>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {POSES.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => updateField('pose', p.id)}
              className={`rounded-xl border px-3 py-2 text-xs font-medium transition ${
                local.pose === p.id
                  ? 'border-[#B4925A] bg-[#FAF4EA] text-[#111111] ring-1 ring-[#B4925A]'
                  : 'border-[#E5E0D8] bg-white text-[#5C5852] hover:border-[#111111]'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {/* Hairstyle & Skin Tone */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <div className="space-y-2">
          <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
            Hairstyle
          </label>
          <select
            value={local.hairstyle}
            onChange={(e) => updateField('hairstyle', e.target.value)}
            className="w-full rounded-xl border border-[#D7D1C8] bg-white px-3 py-2.5 text-xs font-medium text-[#111111]"
          >
            {HAIRSTYLES.map((h) => (
              <option key={h.id} value={h.id}>
                {h.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2">
          <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
            Skin / Finish Tone
          </label>
          <div className="flex items-center gap-2.5 pt-1">
            {SKIN_TONES.map((hex) => (
              <button
                key={hex}
                type="button"
                onClick={() => updateField('skin_tone', hex)}
                className={`h-8 w-8 rounded-full border-2 transition ${
                  local.skin_tone === hex ? 'border-[#111111] scale-110' : 'border-transparent'
                }`}
                style={{ backgroundColor: hex }}
                title={hex}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
