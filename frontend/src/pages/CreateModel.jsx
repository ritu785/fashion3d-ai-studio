import React, { useState } from 'react';
import { Sparkles, ScanSearch, ArrowRight } from 'lucide-react';
import ImageUploader from '../components/ImageUploader';
import ImagePreview from '../components/ImagePreview';
import ProgressTracker from '../components/ProgressTracker';
import AvatarControls from '../components/AvatarControls';

export default function CreateModel({
  activeProject,
  activeAnalysis,
  avatarConfig,
  onAvatarConfigChange,
  activeJob,
  onUploadAndAnalyze,
  onGenerateModel,
  onCancelJob,
  onRetryJob,
  onNavigate,
  isUploading,
  uploadProgress,
  isAnalyzing,
  isGenerating,
}) {
  const [primary, setPrimary] = useState(null);
  const [references, setReferences] = useState([]);
  const [projectName, setProjectName] = useState('');
  const [localError, setLocalError] = useState('');

  const handleAnalyzeClick = async () => {
    if (!primary?.file) return;
    setLocalError('');
    try {
      await onUploadAndAnalyze({
        file: primary.file,
        referenceFiles: references.map((r) => r.file),
        projectName: projectName.trim(),
      });
    } catch (err) {
      setLocalError(err.message);
    }
  };

  const handleGenerateClick = async () => {
    setLocalError('');
    try {
      if (!activeProject?.original_image_url && primary?.file) {
        const res = await onUploadAndAnalyze({
          file: primary.file,
          referenceFiles: references.map((r) => r.file),
          projectName: projectName.trim(),
        });
        await onGenerateModel({
          projectId: res.projectId,
          imageUrl: res.imageUrl,
          analysisId: res.analysis?.analysis_id,
          avatarConfig,
        });
      } else if (activeProject) {
        await onGenerateModel({
          projectId: activeProject.id,
          imageUrl: activeProject.original_image_url,
          analysisId: activeAnalysis?.analysis_id,
          avatarConfig,
        });
      }
    } catch (err) {
      setLocalError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-[#B4925A]">
            Step-by-Step Studio Workflow
          </span>
          <h1 className="font-editorial text-3xl font-medium text-[#111111]">
            Create 3D Fashion Model
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!primary?.file || isUploading || isAnalyzing}
            onClick={handleAnalyzeClick}
            className="inline-flex items-center gap-2 rounded-xl border border-[#111111] bg-white px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-[#111111] hover:bg-[#F3EFE9] disabled:opacity-40"
          >
            <ScanSearch className="h-4 w-4" />
            {isAnalyzing ? 'Analyzing Design...' : '1. Analyze Fashion Image'}
          </button>
          <button
            type="button"
            disabled={(!primary?.file && !activeProject?.original_image_url) || isGenerating || isUploading}
            onClick={handleGenerateClick}
            className="inline-flex items-center gap-2 rounded-xl bg-[#111111] px-5 py-2.5 text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#2E2E32] disabled:opacity-40"
          >
            <Sparkles className="h-4 w-4" />
            {isGenerating ? 'Reconstructing 3D...' : '2. Generate 3D Fashion Model'}
          </button>
        </div>
      </div>

      {localError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {localError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-7">
          <div className="studio-card p-5 space-y-4">
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-[#2E2E32]">
                Project Title (Optional)
              </label>
              <input
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="e.g., Crimson Bridal Lehenga Couture"
                className="mt-1.5 w-full rounded-xl border border-[#D7D1C8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm text-[#111111] focus:border-[#111111] focus:outline-none"
              />
            </div>

            <ImageUploader
              primaryFile={primary?.file}
              primaryPreview={primary?.previewUrl}
              referenceFiles={references.map((r) => r.file)}
              referencePreviews={references.map((r) => r.previewUrl)}
              onSelectPrimary={(item) => setPrimary(item)}
              onRemovePrimary={() => setPrimary(null)}
              onAddReferences={(items) => setReferences((prev) => [...prev, ...items].slice(0, 4))}
              onRemoveReference={(idx) => setReferences((prev) => prev.filter((_, i) => i !== idx))}
              uploadProgress={uploadProgress}
              isUploading={isUploading}
            />
          </div>
        </div>

        <div className="lg:col-span-5">
          <ImagePreview
            imageUrl={activeProject?.original_image_url || primary?.previewUrl}
            segmentationUrl={activeAnalysis?.segmentation_url}
            referenceUrls={activeProject?.reference_image_urls || references.map((r) => r.previewUrl)}
            imageQuality={activeAnalysis?.image_quality}
          />
        </div>
      </div>

      {/* Live 12-stage backend progress */}
      {activeJob && (
        <div className="space-y-3">
          <ProgressTracker job={activeJob} onCancel={onCancelJob} onRetry={onRetryJob} />
          {activeJob.status === 'completed' && (
            <div className="flex flex-wrap justify-end gap-3">
              <button
                type="button"
                onClick={() => onNavigate('analysis')}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D7D1C8] bg-white px-4 py-2 text-xs font-medium text-[#111111]"
              >
                Inspect AI Analysis Report
              </button>
              <button
                type="button"
                onClick={() => onNavigate('studio')}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#B4925A] px-5 py-2 text-xs font-semibold uppercase tracking-wider text-white"
              >
                Open 3D Fashion Studio <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      )}

      {/* Quick Avatar Preset Selection */}
      <AvatarControls
        config={avatarConfig}
        onChange={onAvatarConfigChange}
        hasActiveModel={false}
      />
    </div>
  );
}
