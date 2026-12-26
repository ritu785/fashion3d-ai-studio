# Fashion3D AI Studio — Universal AI Fashion Image-to-3D Model Generator

A modular, full-stack AI fashion technology web application that analyzes uploaded fashion photographs or sketches, extracts garment attributes, colors, silhouette profiles, and pose cues, reconstructs an anatomically proportioned 3D human avatar and image-driven 3D garment geometry with PBR fabric textures, fits the outfit onto the avatar, renders multi-angle studio PNG previews, and provides an interactive 360° Three.js / React Three Fiber studio with customization and validated **GLB / GLTF / OBJ / PNG** exports.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, Tailwind CSS, Three.js, React Three Fiber (`@react-three/fiber` + `@react-three/drei`), `GLTFLoader`, `OrbitControls`.
- **Backend (`backend/`)**: Python 3.11+, FastAPI, SQLAlchemy (SQLite by default for zero-config local launch, PostgreSQL ready via `DATABASE_URL`), JWT (`PyJWT`) + `bcrypt` authentication, `slowapi` rate limiting, background worker queue (`generation_worker.py`).
- **Computer Vision & 3D Reconstruction (`backend/app/services/` & `ai_models/`)**:
  - **Segmentation**: `RembgGrabCutSegmenter` (ONNX U2-Net via `rembg` when weights are cached + OpenCV edge-aware GrabCut & skin separation) + modular `SAM2Adapter` hook.
  - **Pose & Framing**: `CVPoseEstimator` (MediaPipe Pose when installed + OpenCV HOG / anatomical contour landmark estimation, visible/occluded region detection, multi-person & garment-only diagnostics).
  - **Fashion Parsing**: `FashionAttributeParser` (64-slice vertical silhouette width extraction, neckline concavity geometry, sleeve span classification, CIE Lab K-Means color palette, surface texture/embroidery/border detection, Observed vs AI-Estimated separation).
  - **3D Human Avatar**: `reconstruct_human_avatar` (articulated lofted torso, head, hairstyle, arms, hands, legs, feet across feminine, masculine, child, mannequin types, 5 body proportions, 8 poses) + SMPL adapter slot.
  - **3D Garment Reconstruction**: `reconstruct_garment_3d` (image-silhouette-driven 3D cloth shell, carved neckline geometry, 3D sleeves, bifurcated trouser/jeans geometry, radial pleated lehenga/skirt geometry, diagonal 3D saree *pallu* drape, tailored suit lapels & buttons).
  - **PBR Fabric Textures & Fitting**: `generate_pbr_fabric_textures` (front UV projection from segmented garment pixels + synthesized back fabric + tangent-space normal map + calibrated roughness/metallic maps) + `fit_garment_to_avatar`.
  - **Export & Studio Rendering**: `export_model_assets` (validated `GLB`, `GLTF`, `OBJ+MTL`, and z-buffered 3D PNG renders for Front, Back, Side, 3/4, White Studio, and Transparent RGBA).

---

## Quick Start (Local Development)

### 1. Environment Configuration
Copy `.env.example` to `.env` and update `SECRET_KEY` for production:
```bash
cp .env.example .env
```

### 2. Python Backend Setup
```bash
# Activate the virtual environment in the project root
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

pip install -r requirements.txt

# Start FastAPI server from backend/
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs are available at `http://127.0.0.1:8000/docs`.

### 3. React + Three.js Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Click **"Enter Studio as Demo Designer"** or register your own account.

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Create user account (bcrypt + JWT) |
| `POST` | `/api/auth/login` | Authenticate user |
| `POST` | `/api/auth/demo` | Provision/login studio demo account |
| `POST` | `/api/upload-image` | Upload primary + optional reference fashion images |
| `POST` | `/api/analyze-image` | Run CV fashion analysis & generate 20-point report |
| `GET` | `/api/analysis/{job_id}` | Fetch analysis job status & report |
| `PATCH` | `/api/analysis/report/{analysis_id}` | Edit AI-detected attributes prior to 3D generation |
| `POST` | `/api/generate-avatar` | Generate standalone configurable 3D avatar GLB |
| `POST` | `/api/reconstruct-garment` | Reconstruct standalone 3D garment GLB |
| `POST` | `/api/generate-fashion-model` | Launch 12-stage async 3D reconstruction job |
| `GET` | `/api/generation-status/{job_id}` | Poll real backend stage progress |
| `POST` | `/api/generation-status/{job_id}/cancel` | Cancel running generation job |
| `POST` | `/api/generation-status/{job_id}/retry` | Retry failed/cancelled job |
| `GET` | `/api/model/{model_id}` | Fetch 3D model URLs, metadata, textures & version history |
| `POST` | `/api/customize-model` | Customize garment/avatar attributes (preserves original v1) |
| `POST` | `/api/export-model` | Export & validate GLB, GLTF, OBJ, PNG renders |
| `GET/POST/PATCH/DELETE` | `/api/projects` | Full private project CRUD + duplicate |

---

## Optional GPU & Licensed AI Model Integration

The application runs end-to-end out of the box on CPU/GPU without external paid APIs. To upgrade specific stages on a CUDA GPU server:

1. **SAM 2 (Meta Segment Anything 2)**:
   - Install `sam2`, download checkpoint, set `SAM2_CHECKPOINT_PATH` and `SEGMENTATION_BACKEND=sam2` in `.env`.
2. **SMPL / SMPL-X Parametric Body**:
   - Obtain academic or commercial license from Max Planck Institute (`smpl.is.tue.mpg.de`), place `.pkl` weights in a folder, and set `SMPL_MODEL_DIR` in `.env`.
3. **TRELLIS / Hunyuan3D-2**:
   - Requires CUDA GPU (>= 16 GB VRAM). Configure `TRELLIS_MODEL_ID` / `HUNYUAN3D_MODEL_ID` and `HUGGINGFACE_TOKEN` in `.env`.
4. **Blender Cloth Simulation**:
   - Install Blender 3.6+ and set `BLENDER_EXECUTABLE` in `.env`.

Check live integration status anytime via `GET /api/capabilities` or the **Settings** tab in the UI.

---

## Running Automated Tests

```bash
.venv\Scripts\python.exe -m pytest tests -v
```
The test suite in `tests/test_fashion3d_pipeline.py` validates authentication, upload validation, all **10 required fashion input categories** (saree, bridal lehenga, western gown, formal suit, t-shirt & jeans, garment-only product photo, fashion illustration, low-light photo, multi-person photo, partially occluded half-body photo), 12-stage 3D reconstruction, customization versioning, project CRUD, and validated GLB/GLTF/OBJ/PNG exports.
