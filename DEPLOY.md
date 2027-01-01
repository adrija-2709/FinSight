# Deploying FinSight to Android

FinSight is already prepped for **PWA installation on Android**, **cloud deployment**, and optional **Capacitor APK** packaging.

---

## Option 1: Install as an Android App via PWA (Recommended)

### Step 1 — Deploy `backend/` (Railway or Render)
1. Push `finance-tracker` to a **private GitHub repo**.
2. Create a new web service pointing to the `backend/` folder (it includes a ready-to-use `Dockerfile`).
3. Mount a **persistent volume** at `/data` so your SQLite database survives redeploys.
4. Set these environment variables on the backend:
   - `FINSIGHT_DB_PATH=/data/finance.db`
   - `FINSIGHT_ACCESS_PIN=your-secret-pin` *(turns on the lock screen automatically)*
   - `FINSIGHT_ALLOWED_ORIGINS=https://your-frontend.vercel.app`
5. Copy your live backend URL (e.g., `https://finsight-api.up.railway.app`).

### Step 2 — Deploy `frontend/` (Vercel or Netlify)
1. Import the same repo into **Vercel** and set **Root Directory** to `frontend`.
2. Add the environment variable:
   - `VITE_API_URL=https://finsight-api.up.railway.app/api`
3. Deploy! (`vercel.json` is already configured.)

### Step 3 — Install on Your Android Phone
1. Open your Vercel URL in **Chrome on Android**.
2. Tap **⋮ → Add to Home screen / Install app**.
3. FinSight installs with its baby-pink icon and opens full-screen without browser bars.

---

## Option 2: Build a Real `.apk` with Capacitor (Optional)
Use the same deployed `VITE_API_URL`:

```powershell
cd frontend
# Create frontend/.env with VITE_API_URL=https://your-backend-url.com/api
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap init FinSight com.finsight.app --web-dir dist
npm run build
npx cap add android
npx cap sync android
npx cap open android
```
In Android Studio: **Build → Build Bundle(s) / APK(s) → Build APK(s)**.

---

## Option 3: Local Wi-Fi Only (No Cloud Hosting)
Run on your PC while connected to the same Wi-Fi as your phone:

```powershell
# Terminal 1 (backend)
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000

# Terminal 2 (frontend)
cd frontend
npm run dev -- --host
```
Find your PC's IPv4 address (`ipconfig`) and open `http://<YOUR_PC_IP>:5173` on your phone.
