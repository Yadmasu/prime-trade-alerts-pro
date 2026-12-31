// Only non-secret setup information belongs on the dashboard.
(() => {
  const el=id=>document.getElementById(id);
  const standalone=()=>navigator.standalone===true||matchMedia('(display-mode: standalone)').matches;
  const apple=/iPhone|iPod|iPad/.test(navigator.userAgent)||
    (navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
  const button=el('alertsToggle'), detail=el('deviceDetail');
  let worker='checking';
  function diagnostics(){
    detail.textContent=[location.origin,standalone()?'Home Screen':'browser',
      'permission '+(window.Notification?.permission||'unavailable'),'worker '+worker].join(' · ');
  }
  function show(label,message,active=false){
    el('notificationPillText').textContent=label;
    el('notificationPill').classList.toggle('live',active);
    el('deviceMessage').textContent=message;
    diagnostics();
  }
  function failure(stage,error){
    const reason=String(error?.message||error||'Unknown failure');
    const domain=reason.match(/Can only be used on: (https:\/\/[\w.-]+)/i);
    if(domain)show('ORIGIN MISMATCH','OneSignal allows '+domain[1]+'. This site needs its own push configuration. Your iOS settings cannot fix this.');
    else show('PUSH UNAVAILABLE',stage+' · '+(error?.name||'Error')+' · '+reason.replace(/https?:\/\/[^ ]+/g,'[URL]').replace(/[A-Za-z0-9_-]{24,}/g,'[redacted]').slice(0,150));
  }
  el('notificationPill').onclick=()=>{
    button.scrollIntoView({behavior:'smooth',block:'center'});
    button.focus({preventScroll:true});
  };
  async function register(path){
    if(!isSecureContext)throw Error('HTTPS is required');
    if(apple&&!standalone())throw Error('Open the existing PRIME Home Screen icon instead of a browser tab.');
    if(!navigator.serviceWorker||!window.PushManager||!window.Notification)
      throw Error('Web Push is unavailable in this browser context.');
    const url=new URL(path,location.href);
    const reg=await navigator.serviceWorker.register(url.href,{scope:new URL('./',url).href,updateViaCache:'none'});
    const check=()=>reg.active?.scriptURL===url.href&&reg.active.state==='activated';
    for(let i=0;i<100&&!check();i++)await new Promise(resolve=>setTimeout(resolve,100));
    if(!check())throw Error('Worker did not activate for this scope');
    worker='active '+new URL(reg.scope).pathname;
    diagnostics();
    return reg;
  }
  diagnostics();
  document.addEventListener('visibilitychange',diagnostics);
  window.primeDevice={register,show,failure,button};
})();

(async()=>{
  const {register,show,failure,button}=window.primeDevice;
  const remove=document.getElementById('unpair'),login=document.getElementById('pushLogin');
  let reg,key,sub,pending=false;
  const pill=document.getElementById('notificationPill');
  const settings=pill.onclick;
  pill.onclick=async()=>{
    if(!pending)return settings();
    try{
      show('OPENING TEST','Looking up the latest test…');
      const r=await fetch('/api/notifications',{cache:'no-store'});
      if(r.status===401){location.href='/account.html#notifications';return;}
      if(!r.ok)throw Error('Notification History unavailable');
      const test=(await r.json()).events.find(e=>e.signal.kind==='test'&&e.status==='accepted');
      if(!test||!/^[a-f0-9]{32}$/.test(test.id))throw Error('Test unavailable. Open Notification History.');
      location.href='/confirmed.html?signal='+test.id+'&test=1';
    }catch(e){failure('Open test',e);settings();}
  };
  function awaiting(text){
    pending=true;
    pill.setAttribute?.('aria-label','Open latest iPhone test');
    show('OPEN TEST',text+' Tap OPEN TEST at the top, then Confirm receipt.');
  }
  const api=async(action)=>{
    const r=await fetch('/api/device',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action,subscription:sub})});
    if(r.status===401){login.hidden=false;throw Error('Sign in to PRIME and return to Markets.');}
    if(r.status===403)throw Error('Owner verification required. Device unchanged.');
    if(!r.ok)throw Error('Device check failed · HTTP '+r.status);
    const result=await r.json();
    if(result.error)throw Error(({cooldown:'A test was just requested. Wait 90 seconds before retrying.',
      blocked:'Test requires a paused sender with trading off.',delivery:'Apple did not accept the test. Check your connection.'})[result.error]||'Test unavailable');
    return result;
  };
  async function refresh(){
    sub=await reg.pushManager.getSubscription();
    pending=false;
    remove.hidden=!sub;
    if(!sub){
      show('READY TO PAIR','Tap to send a single no-trade test to this iPhone.');
      return;
    }
    if(!sub.endpoint.startsWith('https://web.push.apple.com/'))
      throw Error('This installation is not using Apple Web Push.');
    const old=sub.options?.applicationServerKey;
    if(old&&(old.byteLength!==key.length||new Uint8Array(old).some((v,i)=>v!==key[i])))
      throw Error('This site has a previous push key. Disconnect this device before pairing.');
    const state=await api('check');
    if(state.pending)awaiting('Test pending.');
    else if(state.matched)show('DEVICE VERIFIED','This subscription matches the confirmed sender destination.',true);

    else show('READY TO PAIR','Subscription found. Send a test to confirm the current device.');
  }
  try{
    if(location.origin!=='https://prime-v6-staging-production.up.railway.app')
      throw Error('Open the Railway production dashboard to pair your iPhone.');
    reg=await register('prime-worker.js');
    const r=await fetch('/api/push-status',{cache:'no-store'});
    const cfg=(await r.json()).apple;
    if(!cfg?.publicKey)throw Error('Railway sender configuration is unavailable.');
    key=Uint8Array.from(atob(cfg.publicKey.replace(/-/g,'+').replace(/_/g,'/')),x=>x.charCodeAt(0));
    if(!/iPhone|iPad|iPod/.test(navigator.userAgent)&&!(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)){
      show('IPHONE REQUIRED','Open PRIME from the existing iPhone Home Screen icon to pair.');
      button.hidden=true;
      return;
    }
    button.textContent='PAIR IPHONE · SEND TEST';
    button.onclick=async()=>{
      button.disabled=true;
      try{
        if(Notification.permission==='default')await Notification.requestPermission();
        if(Notification.permission!=='granted')throw Error('Notifications are disabled for this installation.');
        sub=sub||await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});
        remove.hidden=false;
        const result=await api('test');
        awaiting(result.accepted+' accepted.');
      }catch(e){failure('Pair iPhone',e);}
      finally{button.disabled=false;}
    };
    remove.onclick=async()=>{
      remove.disabled=true;
      try{
        if(sub.endpoint.startsWith('https://web.push.apple.com/'))await api('remove');
        await sub.unsubscribe();
        await refresh();
      }catch(e){failure('Disconnect',e);}
      finally{remove.disabled=false;}
    };
    navigator.serviceWorker.addEventListener?.('message',event=>{
      if(event.data?.type==='prime-test-ready')awaiting('Test received on this device.');
    });
    document.addEventListener('visibilitychange',()=>{
      if(!document.hidden&&!button.disabled)refresh().catch(e=>failure('Mapping',e));
    });
    button.disabled=false;
    await refresh();
  }catch(error){failure('iPhone setup',error);}
})();
