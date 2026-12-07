# Web app hosting (Cloudflare Pages)

Live site: https://svitlo-planer.pages.dev (Cloudflare Pages project `svitlo-planer`).
API: https://svitlo-planer.onrender.com (Render Free, see `server/Dockerfile`).

## Update the site

1. Build with the production API address. Use `npm run build:web`, not a bare
   `expo export`: the npm script runs `prebuild:web`, which copies the shipped
   ONNX models into `app/dist/models`; without it the site gets old or missing models.

   ```powershell
   cd app
   $env:EXPO_PUBLIC_API_URL = "https://svitlo-planer.onrender.com"
   npm run build:web
   ```

2. Upload `app/dist`, either way:
   - Cloudflare dashboard: Workers & Pages -> svitlo-planer -> Create deployment -> drag the `dist` folder.
   - CLI (needs `wrangler login` on this machine):
     `npx wrangler@4 pages deploy app/dist --project-name svitlo-planer --branch main`

3. Verify the deployed release from the repository root:

   ```powershell
   node deploy/cloudflare/check-pages-release.mjs
   ```

   It downloads the live bundle and `models/device_type.onnx` and exits 0 only when both the
   model registry inside the bundle and the served model bytes match `ml/models/manifest.json`.
   A stale half-uploaded site fails with different shas, and the app itself would then refuse
   the model and silently fall back to manual input.

`dist` has no `404.html`, so Pages serves `index.html` for every route (expo-router `single` output).
Never put a wrangler config inside `app/dist`: everything in that folder becomes public.

## Server CORS

Render env `SVITLO_CORS_ORIGINS=https://svitlo-planer.pages.dev`. Native apps (APK) are not affected by CORS.
If the site address changes, update this variable in Render -> Environment.
