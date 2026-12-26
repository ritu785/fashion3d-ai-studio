import React, { useRef, useState } from 'react';
import { UploadCloud, ImagePlus, X, RefreshCw, AlertCircle, CheckCircle2 } from 'lucide-react';

const ALLOWED_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
const ALLOWED_EXTS = ['.jpg', '.jpeg', '.png', '.webp'];
const MAX_SIZE_BYTES = 25 * 1024 * 1024;

export default function ImageUploader({
  primaryFile,
  primaryPreview,
  referenceFiles = [],
  referencePreviews = [],
  onSelectPrimary,
  onRemovePrimary,
  onAddReferences,
  onRemoveReference,
  uploadProgress = 0,
  isUploading = false,
}) {
  const fileInputRef = useRef(null);
  const refInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState('');

  const validateImageFile = (file) =>
    new Promise((resolve, reject) => {
      const ext = `.${(file.name.split('.').pop() || '').toLowerCase()}`;
      if (!ALLOWED_TYPES.includes(file.type) && !ALLOWED_EXTS.includes(ext)) {
        reject(new Error(`"${file.name}" is not supported. Use JPG, JPEG, PNG, or WEBP.`));
        return;
      }
      if (file.size > MAX_SIZE_BYTES) {
        reject(new Error(`"${file.name}" exceeds the 25 MB limit.`));
        return;
      }
      if (file.size < 1024) {
        reject(new Error(`"${file.name}" appears empty or corrupted.`));
        return;
      }
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        if (img.width < 128 || img.height < 128) {
          URL.revokeObjectURL(url);
          reject(new Error(`"${file.name}" (${img.width}x${img.height}) is below 128x128 minimum resolution.`));
          return;
        }
        resolve({ file, previewUrl: url, width: img.width, height: img.height });
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error(`"${file.name}" could not be decoded as a valid image.`));
      };
      img.src = url;
    });

  const handlePrimaryFiles = async (files) => {
    if (!files || files.length === 0) return;
    setError('');
    try {
      const validated = await validateImageFile(files[0]);
      onSelectPrimary(validated);
      if (files.length > 1 && onAddReferences) {
        const extra = [];
        for (let i = 1; i < Math.min(files.length, 5); i += 1) {
          extra.push(await validateImageFile(files[i]));
        }
        onAddReferences(extra);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReferenceFiles = async (files) => {
    if (!files || files.length === 0) return;
    setError('');
    try {
      const list = [];
      for (let i = 0; i < Math.min(files.length, 4 - referenceFiles.length); i += 1) {
        list.push(await validateImageFile(files[i]));
      }
      if (list.length > 0 && onAddReferences) {
        onAddReferences(list);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handlePrimaryFiles(e.dataTransfer.files);
        }}
        onClick={() => !primaryFile && fileInputRef.current?.click()}
        className={`relative rounded-2xl border-2 border-dashed transition-all duration-200 ${
          dragActive
            ? 'border-[#111111] bg-[#F3EFE9]'
            : primaryFile
            ? 'border-[#D7D1C8] bg-white'
            : 'border-[#D2CBC0] bg-[#FAF8F5] hover:border-[#111111] cursor-pointer'
        } p-6`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          multiple
          className="hidden"
          onChange={(e) => {
            handlePrimaryFiles(e.target.files);
            e.target.value = '';
          }}
        />

        {!primaryFile ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-[#111111] text-[#FAF8F5]">
              <UploadCloud className="h-6 w-6" />
            </div>
            <h3 className="font-editorial text-xl font-medium text-[#111111]">
              Drop Fashion Photograph or Sketch Here
            </h3>
            <p className="mt-2 max-w-md text-sm text-[#5C5852]">
              Supports sarees, lehengas, gowns, suits, casual wear, garment-only product photos,
              mannequins, and fashion illustrations.
            </p>
            <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  fileInputRef.current?.click();
                }}
                className="rounded-full bg-[#111111] px-5 py-2.5 text-xs font-medium uppercase tracking-widest text-white transition hover:bg-[#2E2E32]"
              >
                Browse Image
              </button>
              <span className="text-xs text-[#7B756D]">JPG, JPEG, PNG, WEBP · Max 25 MB</span>
            </div>
          </div>
        ) : (
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div className="relative h-36 w-28 shrink-0 overflow-hidden rounded-xl border border-[#E5E0D8] bg-[#F3EFE9]">
              <img
                src={primaryPreview}
                alt="Uploaded fashion reference"
                className="h-full w-full object-cover"
              />
            </div>
            <div className="flex-1 space-y-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                <span className="text-sm font-medium text-[#111111]">{primaryFile.name}</span>
              </div>
              <p className="text-xs text-[#6B665F]">
                {(primaryFile.size / (1024 * 1024)).toFixed(2)} MB · Validated reference image
              </p>
              {isUploading && (
                <div className="space-y-1">
                  <div className="flex justify-between text-[11px] text-[#5C5852]">
                    <span>Uploading to studio...</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E5E0D8]">
                    <div
                      className="h-full bg-[#111111] transition-all duration-200"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    fileInputRef.current?.click();
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#D7D1C8] bg-white px-3 py-1.5 text-xs font-medium text-[#111111] hover:bg-[#F3EFE9]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Replace Image
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemovePrimary();
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5D5D5] bg-white px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                >
                  <X className="h-3.5 w-3.5" />
                  Remove
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Multi-reference image support */}
      <div className="studio-panel p-4">
        <div className="flex items-center justify-between">
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
              Additional Reference Angles (Optional)
            </h4>
            <p className="text-xs text-[#6B665F]">
              Add back, side, or close-up embroidery images for higher 3D reconstruction accuracy.
            </p>
          </div>
          {referenceFiles.length < 4 && (
            <button
              type="button"
              onClick={() => refInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#111111] px-3 py-1.5 text-xs font-medium text-[#111111] hover:bg-[#111111] hover:text-white transition"
            >
              <ImagePlus className="h-3.5 w-3.5" />
              Add Angle
            </button>
          )}
          <input
            ref={refInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp"
            multiple
            className="hidden"
            onChange={(e) => {
              handleReferenceFiles(e.target.files);
              e.target.value = '';
            }}
          />
        </div>

        {referencePreviews.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-3">
            {referencePreviews.map((src, idx) => (
              <div
                key={src}
                className="group relative h-20 w-16 overflow-hidden rounded-lg border border-[#D7D1C8] bg-white"
              >
                <img src={src} alt={`Reference ${idx + 2}`} className="h-full w-full object-cover" />
                <button
                  type="button"
                  onClick={() => onRemoveReference(idx)}
                  className="absolute right-1 top-1 rounded-full bg-black/75 p-0.5 text-white opacity-90 hover:bg-black"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
