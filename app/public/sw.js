const SHELL_CACHE = 'svitlo-shell-v1';
const DATA_CACHE = 'svitlo-data-v1';
// v2 (T-132): models are now requested as /models/<file>?v=<sha>; bumping the name makes activate
// drop the v1 cache, which still held models under the old fixed URLs.
const ML_CACHE = 'svitlo-ml-v2';
const ACTIVE_CACHES = [SHELL_CACHE, DATA_CACHE, ML_CACHE];

const PRECACHE_URLS = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-512-maskable.png',
  '/icons/apple-touch-icon.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(SHELL_CACHE)
      .then((cache) =>
        Promise.all(
          PRECACHE_URLS.map((url) =>
            cache.add(new Request(url, { cache: 'reload' })).catch(() => undefined),
          ),
        ),
      )
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => !ACTIVE_CACHES.includes(key))
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

function isStaticShellPath(pathname) {
  return (
    pathname.startsWith('/_expo/static/') ||
    pathname.startsWith('/assets/') ||
    pathname.startsWith('/icons/') ||
    pathname === '/favicon.ico' ||
    pathname === '/manifest.webmanifest'
  );
}

function isMlPath(pathname) {
  return pathname.startsWith('/ort/') || pathname.startsWith('/models/');
}

function isApiPath(pathname) {
  return pathname.startsWith('/v1/');
}

async function pruneOtherVersions(url) {
  const cache = await caches.open(ML_CACHE);
  const keys = await cache.keys();
  await Promise.all(
    keys
      .filter((req) => {
        const u = new URL(req.url);
        return u.pathname === url.pathname && u.search !== url.search;
      })
      .map((req) => cache.delete(req)),
  );
}

async function cacheFirst(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response && response.ok) {
    cache.put(request, response.clone()).catch(() => undefined);
  }
  return response;
}

async function networkFirst(request, cacheName, fallbackUrls) {
  const cache = await caches.open(cacheName);
  try {
    const response = await fetch(request);
    if (response && response.ok) {
      cache.put(request, response.clone()).catch(() => undefined);
    }
    return response;
  } catch {
    const direct = await cache.match(request);
    if (direct) return direct;
    if (fallbackUrls) {
      for (const fallback of fallbackUrls) {
        const hit = await caches.match(fallback);
        if (hit) return hit;
      }
    }
    return new Response(
      JSON.stringify({
        error: { code: 'offline', message: 'Network unavailable and no cached data.' },
      }),
      {
        status: 503,
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
      },
    );
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    event.respondWith(
      networkFirst(request, SHELL_CACHE, ['/', '/index.html']),
    );
    return;
  }

  if (isMlPath(url.pathname)) {
    event.respondWith(
      cacheFirst(request, ML_CACHE).then((response) => {
        // A new model version is a new ?v= address; drop the older versions of the same file so the
        // cache keeps one copy per model (T-132).
        if (url.pathname.startsWith('/models/') && url.search) {
          pruneOtherVersions(url).catch(() => undefined);
        }
        return response;
      }),
    );
    return;
  }

  if (isStaticShellPath(url.pathname)) {
    event.respondWith(cacheFirst(request, SHELL_CACHE));
    return;
  }

  if (isApiPath(url.pathname)) {
    event.respondWith(networkFirst(request, DATA_CACHE));
  }
});

self.addEventListener('message', (event) => {
  const data = event.data;
  if (!data || typeof data !== 'object') return;
  if (data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  } else if (data.type === 'CLEAR_DATA_CACHE') {
    event.waitUntil(caches.delete(DATA_CACHE));
  }
});

self.addEventListener('push', (event) => {
  let payload = {};
  if (event.data) {
    try {
      payload = event.data.json();
    } catch {
      payload = { body: event.data.text() };
    }
  }
  const title = typeof payload.title === 'string' && payload.title ? payload.title : 'Світло-Планер';
  const body = typeof payload.body === 'string' ? payload.body : '';
  const url = typeof payload.url === 'string' ? payload.url : '/';

  event.waitUntil(
    Promise.all([
      self.registration.showNotification(title, {
        body,
        icon: '/icons/icon-192.png',
        badge: '/icons/icon-192.png',
        data: { url },
      }),
      self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientsList) => {
        for (const client of clientsList) {
          client.postMessage({ type: 'PUSH_SCHEDULE_UPDATE', payload });
        }
      }),
    ]),
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl =
    event.notification.data && typeof event.notification.data.url === 'string'
      ? event.notification.data.url
      : '/';

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientsList) => {
      for (const client of clientsList) {
        client.postMessage({ type: 'PUSH_SCHEDULE_UPDATE' });
      }
      for (const client of clientsList) {
        if ('focus' in client) {
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
      return undefined;
    }),
  );
});
