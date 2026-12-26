import React, { useState } from 'react';
import { Eye, Layers, Sparkles } from 'lucide-react';
import { resolveAssetUrl } from '../services/api';

export default function ImagePreview({
  imageUrl,
  segmentationUrl,
  referenceUrls = [],
  imageQuality = null,
}) {
  const [viewMode, setViewMode] = useState('original');

  if (!imageUrl) {
    return (
      <div className="studio-panel flex h-80 items-center justify-center p-6 text-center text-sm text-[#7B756D]">
        Upload a fashion image to inspect original framing, segmentation cutout, and quality diagnostics.
      </div>
    );
  }

  const activeSrc = resolveAssetUrl(viewMode === 'cutout' && segmentationUrl ? segmentationUrl : imageUrl);

  return (
    <div className="studio-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-[#E5E0D8] px-4 py-3">
        <span className="text-xs font-semibold uppercase tracking-widest text-[#2E2E32]">
          Reference Inspection
        </span>
        <div className="flex rounded-lg bg-[#F3EFE9] p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setViewMode('original')}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition ${
              viewMode === 'original' ? 'bg-white text-[#111111] shadow-sm' : 'text-[#6B665F]'
            }`}
          >
            <Eye className="h-3.5 w-3.5" />
            Original
          </button>
          {segmentationUrl && (
            <button
              type="button"
              onClick={() => setViewMode('cutout')}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition ${
                viewMode === 'cutout' ? 'bg-white text-[#111111] shadow-sm' : 'text-[#6B665F]'
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              Segmented Cutout
            </button>
          )}
        </div>
      </div>

      <div
        className={`relative flex h-80 items-center justify-center p-4 ${
          viewMode === 'cutout'
            ? 'bg-[radial-gradient(#DDD7CE_1px,transparent_1px)] [background-size:14px_14px] bg-[#FAF8F5]'
            : 'bg-[#F7F4EF]'
        }`}
      >
        <img
          src={activeSrc}
          alt="Fashion input preview"
          className="max-h-full max-w-full rounded-lg object-contain shadow-sm"
        />
      </div>

      {referenceUrls.length > 0 && (
        <div className="border-t border-[#E5E0D8] px-4 py-2.5">
          <p className="mb-2 text-[11px] font-medium uppercase tracking-wider text-[#6B665F]">
            Additional Angles ({referenceUrls.length})
          </p>
          <div className="flex gap-2 overflow-x-auto">
            {referenceUrls.map((u, idx) => (
              <img
                key={u + idx}
                src={resolveAssetUrl(u)}
                alt={`Reference angle ${idx + 1}`}
                className="h-14 w-12 rounded-md border border-[#E5E0D8] object-cover"
              />
            ))}
          </div>
        </div>
      )}

      {imageQuality && (
        <div className="grid grid-cols-3 gap-2 border-t border-[#E5E0D8] bg-[#FAF8F5] px-4 py-3 text-[11px]">
          <div>
            <span className="block text-[#7B756D]">Resolution</span>
            <span className="font-medium text-[#111111]">
              {imageQuality.original_width} × {imageQuality.original_height}
            </span>
          </div>
          <div>
            <span className="block text-[#7B756D]">Lighting</span>
            <span className="font-medium text-[#111111]">
              {imageQuality.is_low_light ? 'Low-light (Enhanced)' : 'Balanced'}
            </span>
          </div>
          <div>
            <span className="block text-[#7B756D]">Clarity</span>
            <span className="inline-flex items-center gap-1 font-medium text-[#111111]">
              <Sparkles className="h-3 w-3 text-[#B4925A]" />
              {imageQuality.quality_grade}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
