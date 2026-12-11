/* Cache only a generic downtime page. Never cache authenticated clinical data or queue medication writes. */
const CACHE='carebridge-downtime-v5';
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.add('/offline.html')).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('carebridge-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{if(e.request.mode==='navigate'&&new URL(e.request.url).origin===self.location.origin&&new URL(e.request.url).pathname==='/')e.respondWith(fetch(e.request).catch(()=>caches.match('/offline.html')));});

self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil((async()=>{const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true});for(const w of windows){if(new URL(w.url).origin===self.location.origin){await w.focus();return;}}await self.clients.openWindow('/');})());});
