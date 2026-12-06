# Web app hosting (Cloudflare Pages)

Live site: https://svitlo-planer.pages.dev (Cloudflare Pages project `svitlo-planer`).
API: https://svitlo-planer.onrender.com (Render Free, see `server/Dockerfile`).

## Update the site

1. Build with the production API address:

   ```powershell
   cd app
   $env:EXPO_PUBLIC_API_URL = "https://svitlo-planer.onrender.com"
   npx expo export --platform web
   ```

2. Upload `app/dist`, either way:
   - Cloudflare dashboard: Workers & Pages -> svitlo-planer -> Create deployment -> drag the `dist` folder.
   - CLI (needs `wrangler login` on this machine):
     `npx wrangler@4 pages deploy app/dist --project-name svitlo-planer --branch main`

`dist` has no `404.html`, so Pages serves `index.html` for every route (expo-router `single` output).
Never put a wrangler config inside `app/dist`: everything in that folder becomes public.

## Server CORS

Render env `SVITLO_CORS_ORIGINS=https://svitlo-planer.pages.dev`. Native apps (APK) are not affected by CORS.
If the site address changes, update this variable in Render -> Environment.
