# Deployment Guide — JobPilot AI

Recommended free-tier production stack:
- **Database**: MongoDB Atlas (Free M0 Cluster)
- **Backend**: Render (Docker Web Service) or Railway
- **Frontend**: Vercel (or Netlify)

---

## Step 1: Set Up MongoDB Atlas (Free)
1. Sign up / log in at https://www.mongodb.com/atlas and create a **Free M0 Cluster**.
2. Create a database user with a strong password.
3. Under **Network Access**, add `0.0.0.0/0` (required so Render/Railway cloud IPs can connect).
4. Click **Connect → Drivers → Python** and copy your connection string:
   ```text
   mongodb+srv://<USER>:<PASSWORD>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```

---

## Step 2: Push Code to a Private GitHub Repository
Make sure `.env` and your personal resume PDFs are **NOT** committed (`.gitignore` already excludes them).

```powershell
cd "c:\Users\mohit\OneDrive\Desktop\job search"
git init
git add .
git status   # Confirm .env and *.pdf are NOT listed!
git commit -m "Initial commit: JobPilot AI"
git branch -M main
git remote add origin https://github.com/MohitGaikwad07/jobpilot-ai.git
git push -u origin main
```

---

## Step 3: Deploy Backend on Render
1. Go to https://render.com → **New → Blueprint** (or **New → Web Service**) and connect your GitHub repo.
2. Render auto-detects `render.yaml` and `backend/Dockerfile`.
3. Fill in these **Environment Variables** (values marked `sync: false`):
   - `MONGODB_URI`: your MongoDB Atlas `mongodb+srv://...` URI
   - `TOKEN_ENCRYPTION_KEY`: generate a Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)
   - `GROQ_API_KEY`: your Groq key *(consider rotating the key shared during development)*
   - `GEMINI_API_KEY`: your Gemini key
   - `GOOGLE_CLIENT_ID`: your OAuth Client ID
   - `GOOGLE_CLIENT_SECRET`: your OAuth Client Secret
   - `GOOGLE_REDIRECT_URI`: `https://<YOUR-RENDER-BACKEND>.onrender.com/api/gmail/oauth/callback`
   - `FRONTEND_URL`: `https://<YOUR-VERCEL-APP>.vercel.app`
4. Deploy and confirm `https://<YOUR-RENDER-BACKEND>.onrender.com/api/health` returns `{"status": "ok", "database": "connected"}`.

> **Important Note on Free-Tier Disk**: Render's free container filesystem resets on redeploy/restart. Re-upload your two PDF resumes after a container redeploy — or switch to MongoDB GridFS / S3 storage if you want permanent cloud PDF storage across redeploys.

---

## Step 4: Deploy Frontend on Vercel
1. Go to https://vercel.com → **Add New Project** → import your GitHub repo.
2. Configure:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Add **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://<YOUR-RENDER-BACKEND>.onrender.com` *(no trailing slash)*
4. Click **Deploy**. (`frontend/vercel.json` handles SPA routing so refreshing `/applications`, `/gmail`, etc. never returns 404.)

---

## Step 5: Update Google Cloud OAuth Redirects
Open your OAuth Client in [Google Cloud Console → Clients](https://console.cloud.google.com/auth/clients):
1. Under **Authorized JavaScript origins**, add:
   - `https://<YOUR-VERCEL-APP>.vercel.app`
   - `https://<YOUR-RENDER-BACKEND>.onrender.com`
2. Under **Authorized redirect URIs**, add:
   - `https://<YOUR-RENDER-BACKEND>.onrender.com/api/gmail/oauth/callback`
3. Click **Save**.
4. Keep your Gmail address listed under **Audience → Test users** (or submit for verification later if opening to other users).

---

## Critical Production Security Notes
- **Authentication**: Currently the React UI operates in single-user mode (`REQUIRE_AUTH=false`). **Before sharing the public URL**, add a login screen gate in the frontend and set `REQUIRE_AUTH=true` + `ADMIN_PASSWORD` so nobody else can access your connected Gmail account or send emails on your behalf!
- **Rotate Keys**: Rotate any API key that was ever pasted into chat before deploying publicly.
- **Keep GitHub Repo Private**: Never expose your application tracker, prompts, or OAuth details unnecessarily.
