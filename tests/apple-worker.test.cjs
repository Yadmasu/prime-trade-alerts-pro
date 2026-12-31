const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
test('Apple tap preserves exact confirmation and test proof only in fragment',async()=>{
  const handlers={},origin='https://prime-v6-staging-production.up.railway.app';
  let shown,url,pending;
  const self={location:{origin},addEventListener:(k,f)=>handlers[k]=f,
    registration:{showNotification:(t,options)=>shown=options},clients:{openWindow:u=>url=new URL(u)}};
  vm.runInNewContext(fs.readFileSync('prime-worker.js','utf8'),{URL,self});
  const id='a'.repeat(32);
  for(const proof of ['b'.repeat(48),null]){
    const waitUntil=p=>pending=p;
    handlers.push({data:{json:()=>({title:'test',id,proof})},waitUntil});
    await pending;
    handlers.notificationclick({notification:{...shown,close(){}},waitUntil});
    await pending;
    assert.equal(url.origin,origin);
    assert.equal(url.pathname,'/confirmed.html');
    assert.equal(url.searchParams.get('signal'),id);
    assert.equal(url.searchParams.get('test'),proof?'1':null);
    assert.equal(url.hash,proof?'#proof='+proof:'');
  }
});
test('Home Screen registration uses production scope and checks exact subscription',async()=>{
  const origin='https://prime-v6-staging-production.up.railway.app',nodes={},actions=[];
  const el=id=>nodes[id]??={classList:{toggle(){}}};
  const sub={endpoint:'https://web.push.apple.com/fixture-1234'};
  const reg={scope:origin+'/',active:{state:'activated',scriptURL:origin+'/prime-worker.js'},
    pushManager:{getSubscription:async()=>sub}};
  const ctx={URL,location:{origin,href:origin+'/'},isSecureContext:true,atob,Notification:{permission:'granted'},
    PushManager:{},navigator:{userAgent:'iPhone',standalone:true,serviceWorker:{register:async(url,opts)=>{
      assert.equal(opts.scope,reg.scope);assert.equal(url,reg.active.scriptURL);return reg;}}},
    document:{getElementById:el,addEventListener(){}},fetch:async(path,opts)=>{
      if(path==='/api/notifications')return {ok:true,json:async()=>({events:[{signal:{kind:'test'},status:'accepted',id:'a'.repeat(32)}]})};
      if(path==='/api/push-status')return {json:async()=>({apple:{publicKey:'AAAA'}})};
      actions.push(JSON.parse(opts.body).action);
      return {ok:true,json:async()=>({matched:true,accepted:'TEST'})};
    }};
  ctx.window=ctx;
  await vm.runInNewContext(fs.readFileSync('push-device.js','utf8'),ctx);
  assert.equal(nodes.notificationPillText.textContent,'DEVICE VERIFIED');
  assert.deepEqual(actions,['check']);
  await nodes.alertsToggle.onclick();
  assert.deepEqual(actions,['check','test']);
  assert.equal(nodes.notificationPillText.textContent,'OPEN TEST');
  await nodes.notificationPill.onclick();
  assert.equal(ctx.location.href,'/confirmed.html?signal='+'a'.repeat(32)+'&test=1');
});
