/**
 * AQAR CRM - Service Worker
 * Version: 1.0.0
 * Features: Offline Fallback, Dynamic Asset Caching, Push Notifications, Fast Navigation
 */

const CACHE_VERSION = 'aqar-crm-v1.0.0';
const STATIC_CACHE = `aqar-static-${CACHE_VERSION}`;
const DYNAMIC_CACHE = `aqar-dynamic-${CACHE_VERSION}`;
const OFFLINE_URL = '/offline/';

// Critical static assets to precache immediately on install
const PRECACHE_ASSETS = [
  '/',
  OFFLINE_URL,
  '/static/manifest.json',
  '/static/css/variables.css',
  '/static/css/main.css',
  '/static/css/components.css',
  '/static/js/app.js',
  '/static/js/pwa.js',
  '/static/icons/icon-192x192.png',
  '/static/icons/icon-512x512.png',
  '/static/icons/favicon-32x32.png',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.rtl.min.css',
  'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css',
  'https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap'
];

// 1. INSTALL EVENT
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      console.log('[ServiceWorker] Pre-caching offline page and core assets');
      return cache.addAll(PRECACHE_ASSETS).catch((err) => {
        console.warn('[ServiceWorker] Failed to cache some precache assets:', err);
      });
    }).then(() => self.skipWaiting())
  );
});

// 2. ACTIVATE EVENT (Cache Cleanup)
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== STATIC_CACHE && key !== DYNAMIC_CACHE) {
            console.log('[ServiceWorker] Removing old cache:', key);
            return caches.delete(key);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// 3. FETCH EVENT
self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Ignore non-GET requests (POST, PUT, DELETE, WebSocket)
  if (request.method !== 'GET') {
    return;
  }

  // Ignore Chrome extensions, internal URLs, or WebSocket
  if (url.protocol === 'chrome-extension:' || url.protocol === 'ws:' || url.protocol === 'wss:') {
    return;
  }

  // Strategy A: HTML Page Navigation (Network-First with Offline Fallback)
  if (request.mode === 'navigate' || request.headers.get('accept')?.includes('text/html')) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          // If successful, clone to dynamic cache for quick reload
          if (response.status === 200) {
            const responseClone = response.clone();
            caches.open(DYNAMIC_CACHE).then((cache) => {
              cache.put(request, responseClone);
            });
          }
          return response;
        })
        .catch(async () => {
          console.log('[ServiceWorker] Network failed; serving offline fallback for:', request.url);
          const cachedResponse = await caches.match(request);
          if (cachedResponse) {
            return cachedResponse;
          }
          const offlinePage = await caches.match(OFFLINE_URL);
          return offlinePage || new Response(
            '<html dir="rtl"><body style="font-family:sans-serif;text-align:center;padding:50px;">' +
            '<h2>عفواً، لا يوجد اتصال بالإنترنت</h2><p>يرجى التحقق من اتصال الشبكة وإعادة المحاولة.</p>' +
            '<button onclick="location.reload()" style="padding:10px 20px;font-size:16px;border-radius:20px;background:#1e40af;color:#fff;border:none;">إعادة المحاولة</button>' +
            '</body></html>',
            { headers: { 'Content-Type': 'text/html; charset=utf-8' } }
          );
        })
    );
    return;
  }

  // Strategy B: Static Assets (Stale-While-Revalidate / Cache-First)
  if (
    url.pathname.startsWith('/static/') || 
    url.hostname.includes('cdn.jsdelivr.net') || 
    url.hostname.includes('fonts.googleapis.com') ||
    url.hostname.includes('fonts.gstatic.com')
  ) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        if (cachedResponse) {
          // Revalidate in background
          fetch(request).then((networkResponse) => {
            if (networkResponse && networkResponse.status === 200) {
              caches.open(STATIC_CACHE).then((cache) => cache.put(request, networkResponse));
            }
          }).catch(() => {/* Ignore network errors during background revalidate */});
          return cachedResponse;
        }

        return fetch(request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            const responseClone = networkResponse.clone();
            caches.open(STATIC_CACHE).then((cache) => cache.put(request, responseClone));
          }
          return networkResponse;
        });
      })
    );
    return;
  }

  // Strategy C: Default Network fetch with Dynamic Cache fallback
  event.respondWith(
    fetch(request).catch(() => caches.match(request))
  );
});

// 4. PUSH NOTIFICATIONS EVENT
self.addEventListener('push', (event) => {
  let data = { title: 'عقار CRM', body: 'لديك إشعار جديد في النظام.', url: '/' };
  if (event.data) {
    try {
      data = event.data.json();
    } catch (e) {
      data.body = event.data.text();
    }
  }

  const options = {
    body: data.body,
    icon: '/static/icons/icon-192x192.png',
    badge: '/static/icons/badge-72x72.png',
    vibrate: [100, 50, 100],
    data: {
      url: data.url || '/'
    },
    dir: 'rtl',
    lang: 'ar',
    actions: [
      { action: 'open', title: 'عرض الآن' },
      { action: 'close', title: 'إغلاق' }
    ]
  };

  event.waitUntil(
    self.registration.showNotification(data.title, options)
  );
});

// 5. NOTIFICATION CLICK EVENT
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  if (event.action === 'close') return;

  const targetUrl = event.notification.data?.url || '/';

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if (client.url === targetUrl && 'focus' in client) {
          return client.focus();
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(targetUrl);
      }
    })
  );
});
