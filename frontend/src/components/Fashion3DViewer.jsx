import React, { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Environment, Lightformer, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { resolveAssetUrl } from '../services/api';
import {
  Maximize2,
  Minimize2,
  RotateCcw,
  RotateCw,
  ZoomIn,
  ZoomOut,
  Box,
  Grid,
  Sparkles,
  Search,
  Layers,
} from 'lucide-react';

const CAMERA_PRESETS = {
  three_quarter: { pos: [1.45, 1.15, 2.05], target: [0, 0.92, 0] },
  front: { pos: [0, 1.02, 2.45], target: [0, 0.92, 0] },
  back: { pos: [0, 1.02, -2.45], target: [0, 0.92, 0] },
  left: { pos: [-2.45, 1.02, 0], target: [0, 0.92, 0] },
  right: { pos: [2.45, 1.02, 0], target: [0, 0.92, 0] },
  closeup: { pos: [0.22, 1.16, 0.85], target: [0, 1.12, 0.05] },
};

function LoadedFashionScene({ glbUrl, viewMode, autoRotate }) {
  const [gltfScene, setGltfScene] = useState(null);
  const [loadError, setLoadError] = useState('');
  const groupRef = useRef();
  const originalMaterialsRef = useRef(new Map());

  useEffect(() => {
    if (!glbUrl) return undefined;
    let cancelled = false;
    setLoadError('');
    const loader = new GLTFLoader();
    loader.load(
      resolveAssetUrl(glbUrl),
      (gltf) => {
        if (cancelled) return;
        const root = gltf.scene;
        const origMap = new Map();
        root.traverse((obj) => {
          if (obj.isMesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            if (obj.geometry) {
              obj.geometry.computeVertexNormals();
            }
            if (obj.material) {
              obj.material.flatShading = false;
              ['map', 'normalMap', 'roughnessMap', 'metalnessMap'].forEach((k) => {
                const tex = obj.material[k];
                if (tex) {
                  tex.anisotropy = 8;
                  tex.minFilter = THREE.LinearMipmapLinearFilter;
                  tex.magFilter = THREE.LinearFilter;
                  tex.needsUpdate = true;
                }
              });
              obj.material.needsUpdate = true;
            }
            origMap.set(obj.uuid, obj.material.clone());
          }
        });
        originalMaterialsRef.current = origMap;
        setGltfScene(root);
      },
      undefined,
      (err) => {
        if (!cancelled) setLoadError(err?.message || 'Failed to load GLB 3D geometry');
      }
    );
    return () => {
      cancelled = true;
    };
  }, [glbUrl]);

  useEffect(() => {
    if (!gltfScene) return;
    gltfScene.traverse((obj) => {
      if (!obj.isMesh) return;
      const orig = originalMaterialsRef.current.get(obj.uuid);
      if (!orig) return;

      if (viewMode === 'wireframe') {
        const mat = orig.clone();
        mat.wireframe = true;
        mat.color = new THREE.Color(obj.name.includes('Avatar') ? '#8B857C' : '#111111');
        mat.map = null;
        obj.material = mat;
      } else if (viewMode === 'solid') {
        obj.material = new THREE.MeshStandardMaterial({
          color: obj.name.includes('Avatar') ? '#DFD8CE' : '#C8BEB0',
          roughness: 0.65,
          metalness: 0.05,
          flatShading: false,
          side: THREE.DoubleSide,
        });
      } else if (viewMode === 'material') {
        const mat = orig.clone();
        mat.wireframe = false;
        mat.flatShading = false;
        if (!obj.name.includes('Avatar')) {
          mat.roughness = Math.max(0.15, (mat.roughness ?? 0.45) * 0.7);
          mat.metalness = Math.min(0.65, (mat.metalness ?? 0.1) + 0.2);
          mat.envMapIntensity = 1.6;
        }
        obj.material = mat;
      } else {
        // realistic & closeup
        const mat = orig.clone();
        mat.wireframe = false;
        mat.flatShading = false;
        mat.side = THREE.DoubleSide;
        obj.material = mat;
      }
    });
  }, [gltfScene, viewMode]);

  useFrame((_, delta) => {
    if (autoRotate && groupRef.current) {
      groupRef.current.rotation.y += delta * 0.45;
    }
  });

  if (loadError || !gltfScene) return null;

  return (
    <group ref={groupRef}>
      <primitive object={gltfScene} />
    </group>
  );
}

function CameraRig({ presetKey, zoomDelta, controlsRef, animatingRef }) {
  const { camera } = useThree();
  const desiredPosRef = useRef(new THREE.Vector3(...CAMERA_PRESETS.three_quarter.pos));
  const desiredTargetRef = useRef(new THREE.Vector3(...CAMERA_PRESETS.three_quarter.target));

  useEffect(() => {
    const preset = CAMERA_PRESETS[presetKey] || CAMERA_PRESETS.three_quarter;
    desiredPosRef.current.set(...preset.pos);
    desiredTargetRef.current.set(...preset.target);
    animatingRef.current = true;
  }, [presetKey, animatingRef]);

  useEffect(() => {
    if (!zoomDelta || !controlsRef.current) return;
    animatingRef.current = false;
    const dir = new THREE.Vector3().subVectors(camera.position, controlsRef.current.target);
    dir.multiplyScalar(zoomDelta > 0 ? 0.82 : 1.22);
    if (dir.length() >= 0.45 && dir.length() <= 6.5) {
      camera.position.copy(controlsRef.current.target).add(dir);
      controlsRef.current.update();
    }
  }, [zoomDelta, camera, controlsRef]);

  useFrame((_, delta) => {
    if (!animatingRef.current || !controlsRef.current) return;
    const alpha = 1 - Math.exp(-delta * 7.5);
    camera.position.lerp(desiredPosRef.current, alpha);
    controlsRef.current.target.lerp(desiredTargetRef.current, alpha);
    controlsRef.current.update();
    if (camera.position.distanceTo(desiredPosRef.current) < 0.01) {
      animatingRef.current = false;
    }
  });

  return null;
}

export default function Fashion3DViewer({ glbUrl, meshStats, modelTitle = '3D Fashion Model' }) {
  const containerRef = useRef(null);
  const controlsRef = useRef(null);
  const animatingRef = useRef(false);
  const [cameraPreset, setCameraPreset] = useState('three_quarter');
  const [viewMode, setViewMode] = useState('realistic');
  const [autoRotate, setAutoRotate] = useState(false);
  const [zoomSignal, setZoomSignal] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen?.();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen?.();
      setIsFullscreen(false);
    }
  };

  useEffect(() => {
    const handler = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', handler);
    return () => document.removeEventListener('fullscreenchange', handler);
  }, []);

  const viewModes = useMemo(
    () => [
      { id: 'realistic', label: 'Realistic', icon: Sparkles },
      { id: 'solid', label: 'Solid', icon: Box },
      { id: 'wireframe', label: 'Wireframe', icon: Grid },
      { id: 'material', label: 'Material', icon: Layers },
      { id: 'closeup', label: 'Close-Up', icon: Search },
    ],
    []
  );

  const handleViewMode = (mode) => {
    setViewMode(mode);
    if (mode === 'closeup') {
      setCameraPreset('closeup');
    } else if (cameraPreset === 'closeup') {
      setCameraPreset('three_quarter');
    }
  };

  return (
    <div
      ref={containerRef}
      className="studio-card flex flex-col overflow-hidden bg-[#FFFFFF]"
    >
      {/* Top Studio Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E0D8] px-4 py-3">
        <div>
          <span className="text-[10px] font-semibold uppercase tracking-widest text-[#B4925A]">
            Interactive 360° Studio Viewport
          </span>
          <h3 className="font-editorial text-lg font-medium text-[#111111]">{modelTitle}</h3>
        </div>

        {/* Viewing Modes */}
        <div className="flex flex-wrap items-center gap-1 rounded-xl bg-[#F3EFE9] p-1">
          {viewModes.map((m) => {
            const Icon = m.icon;
            return (
              <button
                key={m.id}
                type="button"
                onClick={() => handleViewMode(m.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                  viewMode === m.id
                    ? 'bg-[#111111] text-white shadow-sm'
                    : 'text-[#5C5852] hover:text-[#111111]'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {m.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* 3D Canvas */}
      <div className="relative h-[540px] w-full bg-gradient-to-b from-[#FAF8F5] via-[#F4F0EA] to-[#EAE4DA]">
        {glbUrl ? (
          <Canvas
            shadows
            dpr={[1, 2]}
            gl={{
              antialias: true,
              toneMapping: THREE.ACESFilmicToneMapping,
              toneMappingExposure: 1.05,
            }}
            camera={{ position: [1.45, 1.15, 2.05], fov: 38 }}
          >
            <color attach="background" args={['#F6F3EE']} />
            <ambientLight intensity={0.55} />
            <directionalLight
              position={[2.8, 4.2, 3.2]}
              intensity={1.55}
              castShadow
              shadow-bias={-0.0004}
              shadow-mapSize-width={1024}
              shadow-mapSize-height={1024}
            />
            <directionalLight position={[-3.0, 2.0, -2.5]} intensity={0.65} color="#FFF8EE" />
            <spotLight position={[0, 3.5, -2.8]} intensity={0.9} angle={0.45} penumbra={0.8} />

            {/* Procedural studio HDR reflections (works 100% offline) */}
            <Environment resolution={256}>
              <Lightformer form="rect" intensity={2.2} position={[0, 4, 2]} scale={[6, 3, 1]} color="#FFFFFF" />
              <Lightformer form="rect" intensity={1.4} position={[-4, 2, 0]} scale={[4, 4, 1]} color="#FFF6EA" />
              <Lightformer form="rect" intensity={1.2} position={[4, 2, -2]} scale={[4, 4, 1]} color="#EEF2F8" />
            </Environment>

            <Suspense fallback={null}>
              <LoadedFashionScene glbUrl={glbUrl} viewMode={viewMode} autoRotate={autoRotate} />
            </Suspense>

            <ContactShadows position={[0, 0, 0]} opacity={0.35} scale={3.2} blur={2.4} far={2.0} />
            <CameraRig presetKey={cameraPreset} zoomDelta={zoomSignal} controlsRef={controlsRef} animatingRef={animatingRef} />
            <OrbitControls
              ref={controlsRef}
              onStart={() => {
                animatingRef.current = false;
              }}
              enableDamping
              dampingFactor={0.07}
              minDistance={0.45}
              maxDistance={5.5}
              maxPolarAngle={Math.PI * 0.92}
              target={[0, 0.92, 0]}
            />
          </Canvas>
        ) : (
          <div className="flex h-full flex-col items-center justify-center p-8 text-center">
            <Box className="mb-3 h-10 w-10 text-[#C9C2B8]" />
            <p className="font-editorial text-xl text-[#111111]">3D Canvas Ready</p>
            <p className="mt-1 max-w-md text-xs text-[#6B665F]">
              Generate a 3D Fashion Model from an uploaded image to inspect the fitted human avatar and reconstructed garment in 360°.
            </p>
          </div>
        )}

        {/* Mesh Telemetry Pill */}
        {meshStats && (
          <div className="pointer-events-none absolute left-4 top-4 rounded-xl border border-[#E5E0D8] bg-white/90 px-3 py-2 text-[11px] backdrop-blur-sm">
            <p className="font-semibold text-[#111111]">
              {meshStats.vertex_count?.toLocaleString()} Vertices · {meshStats.face_count?.toLocaleString()} Faces
            </p>
            <p className="text-[#6B665F]">
              Parts: {(meshStats.sub_meshes || []).join(', ')}
            </p>
          </div>
        )}

        {/* Right Floating Zoom / Reset / Fullscreen Controls */}
        <div className="absolute right-4 top-4 flex flex-col gap-1.5">
          <button
            type="button"
            title="Zoom In"
            onClick={() => setZoomSignal((s) => (s > 0 ? s + 1 : 1))}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#E5E0D8] bg-white/95 text-[#111111] shadow-sm hover:bg-[#111111] hover:text-white transition"
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <button
            type="button"
            title="Zoom Out"
            onClick={() => setZoomSignal((s) => (s < 0 ? s - 1 : -1))}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#E5E0D8] bg-white/95 text-[#111111] shadow-sm hover:bg-[#111111] hover:text-white transition"
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <button
            type="button"
            title="Auto 360° Turntable"
            onClick={() => setAutoRotate((r) => !r)}
            className={`flex h-9 w-9 items-center justify-center rounded-xl border shadow-sm transition ${
              autoRotate
                ? 'border-[#111111] bg-[#111111] text-white'
                : 'border-[#E5E0D8] bg-white/95 text-[#111111] hover:bg-[#F3EFE9]'
            }`}
          >
            <RotateCw className="h-4 w-4" />
          </button>
          <button
            type="button"
            title="Reset Camera"
            onClick={() => {
              setAutoRotate(false);
              setCameraPreset('three_quarter');
              setZoomSignal(0);
            }}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#E5E0D8] bg-white/95 text-[#111111] shadow-sm hover:bg-[#111111] hover:text-white transition"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          <button
            type="button"
            title="Fullscreen"
            onClick={toggleFullscreen}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#E5E0D8] bg-white/95 text-[#111111] shadow-sm hover:bg-[#111111] hover:text-white transition"
          >
            {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Bottom Camera Angle Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E5E0D8] bg-[#FAF8F5] px-4 py-2.5">
        <span className="text-[11px] font-medium text-[#6B665F]">
          Drag to orbit 360° · Right-drag to pan · Scroll to zoom
        </span>
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: 'front', label: 'Front' },
            { id: 'three_quarter', label: '3/4 View' },
            { id: 'left', label: 'Left Side' },
            { id: 'right', label: 'Right Side' },
            { id: 'back', label: 'Back' },
          ].map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => setCameraPreset(preset.id)}
              className={`rounded-lg px-3 py-1 text-xs font-medium transition ${
                cameraPreset === preset.id
                  ? 'bg-[#111111] text-white'
                  : 'border border-[#DDD7CE] bg-white text-[#2E2E32] hover:bg-[#F3EFE9]'
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
