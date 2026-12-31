self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('push', event=>{
  event.waitUntil((async()=>{
    let msg={};
    try{msg=event.data.json();}catch{}
    const valid=/^[a-f0-9]{32}$/.test(msg.id);
    const test=/^[a-f0-9]{48}$/.test(msg.proof);
    // Keep one short-lived local receipt even after iOS clears the banner.
    const saved=valid&&test?(async()=>{
      const cache=await caches.open('prime-pair-v1');
      await cache.put('/pair-receipt',new Response(JSON.stringify({
        id:msg.id,proof:msg.proof,expires:Date.now()+900000
      })));
    })().catch(()=>{}):null;
    await self.registration.showNotification(valid?msg.title:'PRIME notification',{
      body:valid?msg.body:'Open Notification History to review.',
      tag:valid?msg.id:'prime-history',
      data:valid?{id:msg.id,proof:test?msg.proof:null}:{}
    });
    await saved;
    if(valid&&test&&self.clients.matchAll){
      const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true});
      for(const client of windows)client.postMessage({type:'prime-test-ready'});
    }
  })());
});
self.addEventListener('notificationclick',event=>{
  const {id,proof}=event.notification.data||{};
  event.notification.close();
  const url=new URL('/account.html#notifications',self.location.origin);
  if(/^[a-f0-9]{32}$/.test(id)){
    url.pathname='/confirmed.html';
    url.searchParams.set('signal',id);
    url.hash='';
    if(/^[a-f0-9]{48}$/.test(proof)){
      url.searchParams.set('test','1');
      url.hash='proof='+proof;
    }
  }
  event.waitUntil(self.clients.openWindow(url.href));
});
