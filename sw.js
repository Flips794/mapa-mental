/* =========================================================
   Mapa Mental — service worker (app instalável)
   Guarda os arquivos do aplicativo para ele abrir mesmo sem
   internet. Os DADOS (mapas, documentos, estudos) não passam
   por aqui: ficam na cópia do aparelho e no GitHub.
   Estratégia: rede primeiro (sempre a versão mais nova quando
   há internet); sem internet, a última versão guardada.
   ========================================================= */
const CACHE = 'mapa-mental-app-v3';
const ESSENCIAIS = [
  './', 'index.html', 'manifest.webmanifest', 'css/app.css',
  'js/mescla.js', 'js/sincronia.js', 'js/util.js', 'js/map.js', 'js/docs.js', 'js/outline.js',
  'js/estudos-core.js', 'js/estudos-dados.js', 'js/estudos.js',
  'js/plantinha-core.js', 'js/plantinha-desenho.js', 'js/plantinha-clima.js', 'js/plantinha.js', 'js/concursos.js',
  'js/flash-core.js', 'js/flash.js', 'js/app.js',
  'icons/icone-192.png', 'icons/icone-512.png', 'icons/apple-touch-icon.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ESSENCIAIS.map(u => new Request(u, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('mapa-mental-app-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

function comPrazo(promessa, ms){
  return new Promise((ok, falha) => { const t = setTimeout(() => falha(new Error('demorou')), ms); promessa.then(r => { clearTimeout(t); ok(r); }, err => { clearTimeout(t); falha(err); }); });
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;          // GitHub e outros sites: direto, sem guardar
  if (url.pathname.includes('/api/')) return;              // servidor local: dados, nunca guardar
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const resp = await comPrazo(fetch(req), req.mode === 'navigate' ? 5000 : 8000);
      if (resp && resp.ok && resp.type === 'basic') cache.put(req, resp.clone());
      return resp;
    } catch (err) {
      const guardado = await cache.match(req, { ignoreSearch: true });
      if (guardado) return guardado;
      if (req.mode === 'navigate') { const pagina = await cache.match('index.html') || await cache.match('./'); if (pagina) return pagina; }
      throw err;
    }
  })());
});
