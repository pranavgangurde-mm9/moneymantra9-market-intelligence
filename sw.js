/* MoneyMantra 9 Market Intelligence: website navigation reliability hotfix */
const CACHE_NAME = 'mm9-static-assets-20261226-r5310-install';
const STATIC_ASSETS = ['./brand-logo.png','./icon-192.png','./icon-512.png','./manifest.json'];
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache=await caches.open(CACHE_NAME);
    // Missing assets should never block service worker installation.
    await Promise.allSettled(STATIC_ASSETS.map(async path => {
      const response=await fetch(path,{cache:'no-store'});
      if(response.ok) await cache.put(path,response);
    }));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(key=>key.startsWith('mm9-')&&key!==CACHE_NAME).map(key=>caches.delete(key)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch',event=>{
  const req=event.request;
  if(req.method!=='GET') return;
  const url=new URL(req.url);
  if(url.origin!==self.location.origin)return;
  // Revalidate only the app entry. Never cache market data or HTML here.
  if(req.mode==='navigate'){
    const root=new URL('./',self.registration.scope);
    if(url.pathname===root.pathname||url.pathname===root.pathname+'index.html'){
      event.respondWith(fetch(req,{cache:'no-cache'}));
    }
    return;
  }
  if(req.destination==='document' || /\.html$/i.test(url.pathname) || /\.(?:js|json)$/i.test(url.pathname))return;
  if(!STATIC_ASSETS.some(path=>url.pathname.endsWith(path.slice(1))))return;
  event.respondWith((async()=>{
    const cache=await caches.open(CACHE_NAME);
    const cached=await cache.match(req);
    if(cached)return cached;
    const response=await fetch(req);
    if(response.ok)await cache.put(req,response.clone());
    return response;
  })());
});
