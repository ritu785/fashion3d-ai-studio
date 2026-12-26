import React, { Suspense, lazy, useEffect, useState } from 'react';
import {
  LayoutDashboard,
  PlusCircle,
  ScanSearch,
  Box,
  User,
  Sliders,
  FolderOpen,
  History,
  Download,
  Settings as SettingsIcon,
  Sparkles,
  Menu,
  X,
} from 'lucide-react';
import { api, getApiHost, getAuthToken, setApiHost, setAuthToken } from './services/api';
import Dashboard from './pages/Dashboard';
import CreateModel from './pages/CreateModel';
import AnalysisPanel from './components/AnalysisPanel';
import ImagePreview from './components/ImagePreview';
import AvatarControls from './components/AvatarControls';
import FashionCustomizer from './components/FashionCustomizer';
import ExportPanel from './components/ExportPanel';

const Fashion3DViewer = lazy(() => import('./components/Fashion3DViewer'));
const MyProjects = lazy(() => import('./pages/MyProjects'));
const Settings = lazy(() => import('./pages/Settings'));

function LazyFallback({ label = 'Loading studio module...' }) {
  return (
    <div className="studio-card flex h-72 items-center justify-center p-8 text-xs font-medium uppercase tracking-widest text-[#6B665F]">
      {label}
    </div>
  );
}

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'create', label: 'Create 3D Model', icon: PlusCircle },
  { id: 'analysis', label: 'AI Fashion Analysis', icon: ScanSearch },
  { id: 'studio', label: '3D Fashion Studio', icon: Box },
  { id: 'avatar', label: 'Virtual Fashion Model', icon: User },
  { id: 'customize', label: 'Customize Design', icon: Sliders },
  { id: 'projects', label: 'My Projects', icon: FolderOpen },
  { id: 'history', label: 'Generation History', icon: History },
  { id: 'downloads', label: 'Downloads', icon: Download },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

function AuthGate({ onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showBackend, setShowBackend] = useState(false);
  const [backendUrl, setBackendUrl] = useState(getApiHost());
  const [backendStatus, setBackendStatus] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res =
        mode === 'register'
          ? await api.register({ name, email, password })
          : await api.login({ email, password });
      setAuthToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setError('');
    setLoading(true);
    try {
      const res = await api.demoLogin();
      setAuthToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FAF8F5] px-4">
      <div className="studio-card w-full max-w-md p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#111111] text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <h1 className="font-editorial text-2xl font-medium text-[#111111]">Fashion3D AI Studio</h1>
          <p className="text-xs text-[#6B665F]">
            Universal AI Fashion Image-to-3D Reconstruction Atelier
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === 'register' && (
            <input
              type="text"
              required
              placeholder="Designer Full Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-[#D7D1C8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm"
            />
          )}
          <input
            type="email"
            required
            placeholder="Email Address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border border-[#D7D1C8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm"
          />
          <input
            type="password"
            required
            minLength={6}
            placeholder="Password (min 6 characters)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl border border-[#D7D1C8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm"
          />
          {error && <p className="text-xs text-red-700">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#111111] py-3 text-xs font-semibold uppercase tracking-widest text-white hover:bg-[#2E2E32] disabled:opacity-50"
          >
            {loading ? 'Authenticating...' : mode === 'register' ? 'Create Studio Account' : 'Sign In'}
          </button>
        </form>

        <div className="relative flex items-center py-1">
          <div className="flex-grow border-t border-[#E5E0D8]" />
          <span className="mx-3 text-[11px] uppercase tracking-wider text-[#8E877E]">or</span>
          <div className="flex-grow border-t border-[#E5E0D8]" />
        </div>

        <button
          type="button"
          onClick={handleDemo}
          disabled={loading}
          className="w-full rounded-xl border border-[#111111] bg-white py-2.5 text-xs font-semibold uppercase tracking-wider text-[#111111] hover:bg-[#F3EFE9]"
        >
          Enter Studio as Demo Designer
        </button>

        <p className="text-center text-xs text-[#6B665F]">
          {mode === 'login' ? 'New to Fashion3D?' : 'Already have an account?'}{' '}
          <button
            type="button"
            onClick={() => {
              setMode(mode === 'login' ? 'register' : 'login');
              setError('');
            }}
            className="font-semibold text-[#111111] underline"
          >
            {mode === 'login' ? 'Create account' : 'Sign in'}
          </button>
        </p>

        <div className="border-t border-[#EFECE6] pt-3 text-center">
          <button
            type="button"
            onClick={() => setShowBackend((v) => !v)}
            className="text-[11px] font-medium text-[#7B756D] hover:text-[#111111] underline"
          >
            {showBackend ? 'Hide Backend Connection' : 'Backend Connection Settings'}
          </button>
          {showBackend && (
            <div className="mt-3 space-y-2 rounded-xl border border-[#E5E0D8] bg-[#FAF8F5] p-3 text-left">
              <label className="block text-[10px] font-semibold uppercase tracking-wider text-[#5C5852]">
                FastAPI Backend URL
              </label>
              <div className="flex gap-1.5">
                <input
                  type="url"
                  value={backendUrl}
                  onChange={(e) => setBackendUrl(e.target.value)}
                  placeholder="http://127.0.0.1:8000"
                  className="flex-1 rounded-lg border border-[#D7D1C8] bg-white px-2.5 py-1.5 text-xs"
                />
                <button
                  type="button"
                  onClick={async () => {
                    setApiHost(backendUrl);
                    setBackendStatus('Checking...');
                    try {
                      await api.health();
                      setBackendStatus('Connected!');
                      setError('');
                    } catch (err) {
                      setBackendStatus(`Unreachable (${err.message})`);
                    }
                  }}
                  className="rounded-lg bg-[#111111] px-3 py-1.5 text-[11px] font-medium text-white"
                >
                  Save
                </button>
              </div>
              <div className="flex items-center justify-between text-[11px] text-[#6B665F]">
                <button
                  type="button"
                  onClick={() => {
                    setBackendUrl('http://127.0.0.1:8000');
                    setApiHost('http://127.0.0.1:8000');
                  }}
                  className="underline hover:text-[#111111]"
                >
                  Use local (127.0.0.1:8000)
                </button>
                {backendStatus && <span className="font-medium text-[#111111]">{backendStatus}</span>}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [projects, setProjects] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [capabilities, setCapabilities] = useState(null);

  const [activeProject, setActiveProject] = useState(null);
  const [activeAnalysis, setActiveAnalysis] = useState(null);
  const [activeModel, setActiveModel] = useState(null);
  const [originalModel, setOriginalModel] = useState(null);
  const [activeJob, setActiveJob] = useState(null);

  const [avatarConfig, setAvatarConfig] = useState({
    avatar_type: 'feminine',
    body_proportions: 'average',
    pose: 'standing',
    hairstyle: 'sleek_bun',
    skin_tone: '#D8A98A',
  });

  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSavingCustom, setIsSavingCustom] = useState(false);
  const [isExporting, setIsExporting] = useState(false);

  const refreshWorkspace = async () => {
    try {
      const [projRes, jobsRes, capRes] = await Promise.all([
        api.getProjects(),
        api.getJobs(),
        api.capabilities().catch(() => null),
      ]);
      setProjects(projRes.projects || []);
      setJobs(jobsRes.jobs || []);
      if (capRes) setCapabilities(capRes);
    } catch {
      // ignore on auth expiry
    }
  };

  useEffect(() => {
    const onUnauth = () => {
      setUser(null);
      setAuthChecked(true);
    };
    window.addEventListener('fashion3d:unauthorized', onUnauth);
    const token = getAuthToken();
    if (!token) {
      setAuthChecked(true);
      return () => window.removeEventListener('fashion3d:unauthorized', onUnauth);
    }
    api
      .me()
      .then((u) => {
        setUser(u);
        refreshWorkspace();
      })
      .catch(() => setAuthToken(''))
      .finally(() => setAuthChecked(true));

    return () => window.removeEventListener('fashion3d:unauthorized', onUnauth);
  }, []);

  // Poll active background generation job until completion
  useEffect(() => {
    if (!activeJob || !['queued', 'processing'].includes(activeJob.status)) return undefined;
    const timer = setInterval(async () => {
      try {
        const status = await api.getGenerationStatus(activeJob.job_id);
        setActiveJob(status);
        if (status.status === 'completed') {
          setIsGenerating(false);
          const modelId = status.result_data?.model_id;
          if (modelId) {
            const fullModel = await api.getModel(modelId);
            setActiveModel(fullModel);
            if (fullModel.is_original || !originalModel) {
              setOriginalModel(fullModel);
            }
          }
          if (status.project_id) {
            const proj = await api.getProject(status.project_id);
            setActiveProject(proj);
            if (proj.latest_analysis) setActiveAnalysis(proj.latest_analysis);
          }
          refreshWorkspace();
        } else if (status.status === 'failed' || status.status === 'cancelled') {
          setIsGenerating(false);
          refreshWorkspace();
        }
      } catch {
        // transient poll error
      }
    }, 850);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeJob?.job_id, activeJob?.status]);

  const handleUploadAndAnalyze = async ({ file, referenceFiles, projectName }) => {
    setIsUploading(true);
    setUploadProgress(0);
    try {
      const up = await api.uploadImage(file, referenceFiles, projectName, '', setUploadProgress);
      setIsUploading(false);
      setIsAnalyzing(true);

      const anRes = await api.analyzeImage({
        project_id: up.project_id,
        image_url: up.image_url,
        reference_image_urls: up.reference_image_urls,
        project_name: up.project_name,
        run_async: false,
      });

      const proj = await api.getProject(up.project_id);
      setActiveProject(proj);
      setActiveAnalysis(anRes.analysis);
      await refreshWorkspace();
      return { projectId: up.project_id, imageUrl: up.image_url, analysis: anRes.analysis };
    } finally {
      setIsUploading(false);
      setIsAnalyzing(false);
    }
  };

  const handleGenerateModel = async ({ projectId, imageUrl, analysisId, avatarConfig: cfg }) => {
    setIsGenerating(true);
    const res = await api.generateFashionModel({
      project_id: projectId,
      image_url: imageUrl,
      analysis_id: analysisId,
      avatar_config: cfg || avatarConfig,
    });
    setActiveJob({
      job_id: res.job_id,
      project_id: res.project_id,
      status: 'queued',
      current_stage: 'Uploading image',
      stage_index: 1,
      total_stages: 12,
      progress_percent: 5,
    });
  };

  const handleSaveAnalysisEdits = async (analysisId, draft) => {
    const res = await api.updateAnalysisReport(analysisId, draft);
    setActiveAnalysis(res.analysis);
    await refreshWorkspace();
  };

  const handleApplyCustomization = async (modelId, modifications) => {
    setIsSavingCustom(true);
    try {
      const updated = await api.customizeModel({
        model_id: modelId,
        modifications,
        save_as_new_version: true,
      });
      setActiveModel(updated);
      await refreshWorkspace();
      setActiveTab('studio');
    } finally {
      setIsSavingCustom(false);
    }
  };

  const handleApplyAvatarToModel = async (newAvatarCfg) => {
    setAvatarConfig(newAvatarCfg);
    if (!activeModel) return;
    setIsSavingCustom(true);
    try {
      const updated = await api.customizeModel({
        model_id: activeModel.model_id,
        modifications: newAvatarCfg,
        save_as_new_version: true,
      });
      setActiveModel(updated);
      await refreshWorkspace();
    } finally {
      setIsSavingCustom(false);
    }
  };

  const handleExportModel = async (modelId) => {
    setIsExporting(true);
    try {
      const res = await api.exportModel({
        model_id: modelId,
        formats: ['glb', 'gltf', 'obj', 'png'],
        png_views: ['front', 'back', 'side', 'three_quarter', 'white_studio', 'transparent'],
      });
      setActiveModel((prev) => (prev ? { ...prev, ...res } : prev));
      await refreshWorkspace();
    } finally {
      setIsExporting(false);
    }
  };

  const handleOpenProject = async (proj) => {
    const fresh = await api.getProject(proj.id);
    setActiveProject(fresh);
    setActiveAnalysis(fresh.latest_analysis || null);
    if (fresh.latest_model?.model_id) {
      const fullModel = await api.getModel(fresh.latest_model.model_id);
      setActiveModel(fullModel);
      const origVer = (fullModel.versions || []).find((v) => v.is_original);
      setOriginalModel(origVer || fullModel);
      if (fullModel.avatar_config) setAvatarConfig(fullModel.avatar_config);
      setActiveTab('studio');
    } else if (fresh.latest_analysis) {
      setActiveTab('analysis');
    } else {
      setActiveTab('create');
    }
  };

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF8F5] text-sm text-[#6B665F]">
        Loading Fashion3D AI Studio...
      </div>
    );
  }

  if (!user) {
    return (
      <AuthGate
        onAuthenticated={(u) => {
          setUser(u);
          refreshWorkspace();
        }}
      />
    );
  }

  return (
    <div className="flex min-h-screen bg-[#FAF8F5] text-[#141414]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[#E5E0D8] bg-[#FFFFFF] lg:flex">
        <div className="border-b border-[#E5E0D8] px-6 py-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#111111] text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <span className="block font-editorial text-lg font-medium leading-tight text-[#111111]">
                Fashion3D
              </span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-[#B4925A]">
                AI Studio
              </span>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-xs font-medium transition ${
                  active
                    ? 'bg-[#111111] text-white shadow-sm'
                    : 'text-[#524E48] hover:bg-[#F3EFE9] hover:text-[#111111]'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {activeProject && (
          <div className="border-t border-[#E5E0D8] p-4">
            <span className="block text-[10px] font-semibold uppercase tracking-widest text-[#B4925A]">
              Active Look
            </span>
            <p className="mt-0.5 truncate text-xs font-semibold text-[#111111]">
              {activeProject.project_name}
            </p>
            <p className="truncate text-[11px] text-[#6B665F]">
              {activeAnalysis?.garment_category || activeProject.status}
            </p>
          </div>
        )}
      </aside>

      {/* Main Workspace */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Mobile / Status Header */}
        <header className="flex items-center justify-between border-b border-[#E5E0D8] bg-white px-4 py-3 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="rounded-lg border border-[#E5E0D8] p-2 lg:hidden"
            >
              {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <span className="text-xs font-medium uppercase tracking-widest text-[#6B665F]">
              {NAV_ITEMS.find((i) => i.id === activeTab)?.label}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {activeModel?.version && (
              <span className="hidden rounded-full border border-[#E5E0D8] bg-[#FAF8F5] px-3 py-1 text-[11px] font-medium text-[#111111] sm:inline-block">
                Model v{activeModel.version} {activeModel.is_original ? '(Original)' : '(Customized)'}
              </span>
            )}
            <span className="text-xs font-medium text-[#111111]">{user.name}</span>
          </div>
        </header>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="border-b border-[#E5E0D8] bg-white p-3 lg:hidden">
            <div className="grid grid-cols-2 gap-1.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                      activeTab === item.id ? 'bg-[#111111] text-white' : 'bg-[#FAF8F5] text-[#2E2E32]'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Active View Content */}
        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">
            {activeTab === 'dashboard' && (
              <Dashboard
                user={user}
                projects={projects}
                jobs={jobs}
                onNavigate={setActiveTab}
                onOpenProject={handleOpenProject}
              />
            )}

            {activeTab === 'create' && (
              <CreateModel
                activeProject={activeProject}
                activeAnalysis={activeAnalysis}
                avatarConfig={avatarConfig}
                onAvatarConfigChange={setAvatarConfig}
                activeJob={activeJob}
                onUploadAndAnalyze={handleUploadAndAnalyze}
                onGenerateModel={handleGenerateModel}
                onCancelJob={async (jid) => {
                  const res = await api.cancelGeneration(jid);
                  setActiveJob((prev) => ({ ...prev, ...res }));
                  setIsGenerating(false);
                }}
                onRetryJob={async (jid) => {
                  setIsGenerating(true);
                  const res = await api.retryGeneration(jid);
                  setActiveJob({
                    job_id: res.job_id,
                    status: 'queued',
                    current_stage: 'Uploading image',
                    stage_index: 1,
                    progress_percent: 5,
                  });
                }}
                onNavigate={setActiveTab}
                isUploading={isUploading}
                uploadProgress={uploadProgress}
                isAnalyzing={isAnalyzing}
                isGenerating={isGenerating}
              />
            )}

            {activeTab === 'analysis' && (
              <div className="space-y-6">
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                  <div className="lg:col-span-4">
                    <ImagePreview
                      imageUrl={activeProject?.original_image_url}
                      segmentationUrl={activeAnalysis?.segmentation_url}
                      referenceUrls={activeProject?.reference_image_urls || []}
                      imageQuality={activeAnalysis?.image_quality}
                    />
                  </div>
                  <div className="lg:col-span-8">
                    <AnalysisPanel
                      analysis={activeAnalysis}
                      onSaveEdits={handleSaveAnalysisEdits}
                      isGenerating={isGenerating}
                      onGenerate3D={async (an) => {
                        if (!activeProject) return;
                        await handleGenerateModel({
                          projectId: activeProject.id,
                          imageUrl: activeProject.original_image_url,
                          analysisId: an.analysis_id,
                          avatarConfig,
                        });
                        setActiveTab('create');
                      }}
                    />
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'studio' && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <div className="lg:col-span-8">
                  <Suspense fallback={<LazyFallback label="Loading 3D Studio Viewport..." />}>
                    <Fashion3DViewer
                      glbUrl={activeModel?.glb_url}
                      meshStats={activeModel?.mesh_stats}
                      modelTitle={activeAnalysis?.garment_name || activeProject?.project_name || '3D Fashion Model'}
                    />
                  </Suspense>
                </div>
                <div className="space-y-4 lg:col-span-4">
                  <ImagePreview
                    imageUrl={activeProject?.original_image_url}
                    segmentationUrl={activeAnalysis?.segmentation_url}
                    referenceUrls={activeProject?.reference_image_urls || []}
                  />
                  {activeModel && (
                    <div className="studio-card p-4 space-y-2 text-xs">
                      <h4 className="font-semibold uppercase tracking-wider text-[#2E2E32]">
                        Design Preservation Summary
                      </h4>
                      <p className="text-[#524E48]">
                        <strong>Category:</strong> {activeModel.garment_metadata?.category}
                      </p>
                      <p className="text-[#524E48]">
                        <strong>Silhouette:</strong> {activeModel.garment_metadata?.silhouette}
                      </p>
                      <p className="text-[#524E48]">
                        <strong>Neckline:</strong> {activeModel.garment_metadata?.neckline}
                      </p>
                      <p className="text-[#524E48]">
                        <strong>Sleeves:</strong> {activeModel.garment_metadata?.sleeve_design}
                      </p>
                      <p className="text-[#524E48]">
                        <strong>Back Geometry:</strong> {activeModel.garment_metadata?.back_geometry_status}
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {activeTab === 'avatar' && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <div className="lg:col-span-6">
                  <AvatarControls
                    config={avatarConfig}
                    onChange={setAvatarConfig}
                    hasActiveModel={Boolean(activeModel)}
                    onApplyToModel={handleApplyAvatarToModel}
                    isUpdating={isSavingCustom}
                  />
                </div>
                <div className="lg:col-span-6">
                  <Suspense fallback={<LazyFallback label="Loading 3D Avatar Viewport..." />}>
                    <Fashion3DViewer
                      glbUrl={activeModel?.glb_url}
                      meshStats={activeModel?.mesh_stats}
                      modelTitle="Virtual Avatar Preview"
                    />
                  </Suspense>
                </div>
              </div>
            )}

            {activeTab === 'customize' && (
              <div className="space-y-6">
                <FashionCustomizer
                  activeModel={activeModel}
                  originalModel={originalModel}
                  onApplyCustomization={handleApplyCustomization}
                  isSaving={isSavingCustom}
                />
                {activeModel && (
                  <Suspense fallback={<LazyFallback label="Loading Customized 3D Preview..." />}>
                    <Fashion3DViewer
                      glbUrl={activeModel.glb_url}
                      meshStats={activeModel.mesh_stats}
                      modelTitle={`Customized Preview (v${activeModel.version || 1})`}
                    />
                  </Suspense>
                )}
              </div>
            )}

            {activeTab === 'projects' && (
              <Suspense fallback={<LazyFallback label="Loading Projects Archive..." />}>
                <MyProjects
                  projects={projects}
                  onCreateProject={async (name) => {
                    const p = await api.createProject({ project_name: name });
                    setActiveProject(p);
                    await refreshWorkspace();
                  }}
                  onRenameProject={async (id, name) => {
                    await api.renameProject(id, name);
                    await refreshWorkspace();
                  }}
                  onDuplicateProject={async (id) => {
                    await api.duplicateProject(id);
                    await refreshWorkspace();
                  }}
                  onDeleteProject={async (id) => {
                    await api.deleteProject(id);
                    if (activeProject?.id === id) {
                      setActiveProject(null);
                      setActiveAnalysis(null);
                      setActiveModel(null);
                    }
                    await refreshWorkspace();
                  }}
                  onOpenProject={handleOpenProject}
                />
              </Suspense>
            )}

            {activeTab === 'history' && (
              <div className="studio-card p-6 space-y-4">
                <h1 className="font-editorial text-2xl font-medium text-[#111111]">
                  Generation History
                </h1>
                {jobs.length === 0 ? (
                  <p className="text-sm text-[#6B665F]">No generation jobs recorded yet.</p>
                ) : (
                  <div className="divide-y divide-[#EFECE6]">
                    {jobs.map((j) => (
                      <div key={j.job_id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
                        <div>
                          <p className="font-semibold text-[#111111]">
                            {j.current_stage} ({j.stage_index}/{j.total_stages})
                          </p>
                          <p className="text-[#6B665F]">
                            Job ID: {j.job_id.slice(0, 8)} · Type: {j.job_type} ·{' '}
                            {j.created_at ? new Date(j.created_at).toLocaleString() : ''}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-full bg-[#F3EFE9] px-3 py-1 font-medium">
                            {j.progress_percent}% · {j.status}
                          </span>
                          {j.result_data?.model_id && (
                            <button
                              type="button"
                              onClick={async () => {
                                const m = await api.getModel(j.result_data.model_id);
                                setActiveModel(m);
                                setActiveTab('studio');
                              }}
                              className="rounded-lg bg-[#111111] px-3 py-1.5 text-white"
                            >
                              Open Model
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeTab === 'downloads' && (
              <ExportPanel
                model={activeModel}
                onExport={handleExportModel}
                isExporting={isExporting}
              />
            )}

            {activeTab === 'settings' && (
              <Suspense fallback={<LazyFallback label="Loading Settings..." />}>
                <Settings
                  user={user}
                  capabilities={capabilities}
                  onLogout={() => {
                    setAuthToken('');
                    setUser(null);
                    setProjects([]);
                    setActiveProject(null);
                    setActiveModel(null);
                  }}
                />
              </Suspense>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
