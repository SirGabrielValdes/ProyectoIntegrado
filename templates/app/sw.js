// Service worker de la web app SGR ({{ VERSION_SGR }}).
// Guarda solo la «cáscara» de la app (estilos, código e íconos). Los datos de la API
// nunca se guardan: siempre se piden al servidor.
const CACHE = "sgr-app-{{ VERSION_SGR }}";
const ARCHIVOS = ["/app/",{% for a in archivos %} "{{ a }}"{% if not forloop.last %},{% endif %}{% endfor %}];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARCHIVOS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // Red primero; si no hay conexión, se usa la copia guardada.
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok && ARCHIVOS.includes(url.pathname + url.search)) {
      const copia = r.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copia));
    }
    return r;
  }).catch(() => caches.match(e.request).then((r) => r || caches.match("/app/"))));
});
