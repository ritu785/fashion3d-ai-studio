# Deployment Guide — GitHub + Netlify + FastAPI Backend

## 1. Push to GitHub

1. Install Git (`https://git-scm.com/download/win`) and authenticate with GitHub (`gh auth login` or Personal Access Token).
2. From `C:\Users\saloni\Downloads\fashion3d-ai-studio`:
   ```powershell
   git init
   git add .
   git commit -m "Initial commit: Fashion3D AI Studio (optimized for production)"
   git branch -M main
   git remote add origin https://github.com/<YOUR_USERNAME>/fashion3d-ai-studio.git
   git push -u origin main
   ```
   *(`.gitignore` automatically excludes `.venv/`, `node_modules/`, `frontend/dist/`, `.env`, `storage/` runtime outputs, and `.db` files.)*

---

## 2. Deploy Frontend to Netlify

`netlify.toml` at the repository root is pre-configured with:
- `base = "frontend"`
- `command = "npm run build"`
- `publish = "dist"`
- SPA fallback redirect (`/* -> /index.html`)
- Security headers & immutable caching on `/assets/*`

### Option A: Connect GitHub Repo in Netlify Dashboard (Recommended)
1. Go to **app.netlify.com** -> **Add new site** -> **Import an existing project**.
2. Select your `fashion3d-ai-studio` GitHub repository.
3. Netlify reads `netlify.toml` automatically.
4. Under **Site configuration -> Environment variables**, add:
   - `VITE_API_URL` = `https://<your-hosted-fastapi-backend>` (e.g. from Render, Railway, Fly.io, or Cloud Run)
5. Click **Deploy site**.

### Option B: Netlify CLI
```powershell
npm install -g netlify-cli
netlify login
netlify init
netlify deploy --prod
```

---

## 3. Host the Python AI Backend (FastAPI)

Because the 3D reconstruction pipeline (`trimesh`, `pygltflib`, `opencv-python`, `rembg`, `scikit-learn`) requires Python and persistent compute/storage, host `backend/` using Docker (`backend/Dockerfile`) or `docker-compose.yml` on **Render**, **Railway**, **Fly.io**, or a GPU cloud VM:
- Set `SECRET_KEY`, `DATABASE_URL` (PostgreSQL), and `CORS_ORIGINS=https://<your-site>.netlify.app`.
- `backend/app/main.py` already includes `GZipMiddleware` and allows `https://*.netlify.app` preview/production origins.
