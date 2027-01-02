"use strict";
const byId = id => document.getElementById(id);
const colors = {blue:"#83b4ef", teal:"#63cbb0", red:"#f08088", purple:"#b79be9", orange:"#e5a569", muted:"#a7b4c5"};
const period=900000;
function requireValue(test){if(!test) throw Error("The received signal and its market history could not be verified.");}
function digestBytes(rows){
  const buffer=new ArrayBuffer(rows.length*48), view=new DataView(buffer);
  rows.forEach((r,i)=>["t","o","h","l","c","v"].forEach((k,j)=>view.setFloat64((i*6+j)*8,r[k],false)));
  return buffer;
}
function draw(s,rows,marketOnly=false){
  if(byId('plot').repaint){byId('plot').repaint();return}
  const priceText=p=>p.toFixed(Math.max(0,Math.min(6-(s.size_decimals??0),4-Math.floor(Math.log10(p)))));
  const pivots=PrimeChartExtras.supportResistance(rows);
  byId("pivots").textContent=["support","resistance"].map(name=>
    name.toUpperCase()+" "+(Number.isFinite(pivots[name])?priceText(pivots[name]):"—")).join("   ·   ");
  const names=["ENTRY","SL","TP1","TP2","TP3"], levels=[s.entry,s.stop,s.tp1,s.tp2,s.tp3];
  if(marketOnly) levels.length=0;
  else {
  requireValue(levels.every(x=>Number.isFinite(x)&&x>0));
  const ordered=[s.stop,s.entry,s.tp1,s.tp2,s.tp3]; if(s.side==="SHORT")ordered.reverse();
  requireValue(["LONG","SHORT"].includes(s.side)&&ordered.every((p,i)=>!i||p>ordered[i-1]));
  }
  let fast=rows[0].c,slow=fast,vol=0,weighted=0;
  for(const r of rows){
    fast+=(r.c-fast)*2/10;slow+=(r.c-slow)*2/22;r.fast=fast;r.slow=slow;
    if(r.t>=s.anchor){vol+=r.v;weighted+=(r.h+r.l+r.c)/3*r.v;if(vol)r.avwap=weighted/vol;}
  }
  const last=rows.at(-1), opening=rows.filter(r=>r.t>=s.anchor&&r.t<s.anchor+2*period);
  if(!marketOnly)requireValue(last.c===s.entry && Math.abs(last.avwap-s.anchored_vwap)<=Math.abs(s.anchored_vwap)*1e-9 &&
    opening.length===2 && Math.max(...opening.map(r=>r.h))===s.orh && Math.min(...opening.map(r=>r.l))===s.orl);
  byId("levels").replaceChildren();
  for(const [i,p] of levels.entries()){
    const dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=names[i];dd.textContent=priceText(p);byId("levels").append(dt,dd);
  }
  mountChart(s,rows,marketOnly,priceText,names,levels);
}

// The saved receipt remains the sole source of both candles and trading levels.
function mountChart(s,rows,marketOnly,fmt,names,levels){
  const svg=byId('plot');
  if(svg.repaint){svg.repaint();return}
  const host=document.createElement('section');
  svg.before(host);
  host.innerHTML=`<style>
  #chartPane{background:#0c1420;border:1px solid #26364a;border-radius:13px;padding:9px 7px;color:#b4c5d7;font:12px system-ui;touch-action:pan-y}
  #chartPane.full{position:fixed;inset:0;z-index:1000;overflow:auto;padding: max(10px,env(safe-area-inset-top)) 10px max(10px,env(safe-area-inset-bottom));border:0;border-radius:0}
  #chartPane .tools{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
  #chartPane button{font:600 12px system-ui;padding:7px 9px;min-height:34px;border:1px solid #29394d;border-radius:7px;background:#142132;color:#c4d3e6;cursor:pointer;touch-action:manipulation}
  #chartPane button[aria-pressed=true]{background:#21446b;color:#cce7ff;border-color:#4375a8}
  #chartPane button:disabled{opacity:.42}
  #chartPane .readout{font:11px/1.6 ui-monospace,monospace;min-height:36px;margin:8px 3px 0;font-variant-numeric:tabular-nums}
  #chartPane .strip{display:flex;flex-wrap:wrap;gap:5px;margin:7px 0}
  #chartPane .strip span{padding:5px;background:#162434;border-radius:4px;font-weight:600}
  #chartPane svg{touch-action:none;user-select:none;-webkit-user-select:none}
  #chartPane .caption{font-size:11px;line-height:1.5;margin:4px 2px}
  #legend{gap:9px}#pivots{margin:7px 0;font-size:12px}#market{font-size:22px;margin:12px 0 5px}
  </style><div class="tools"><button data-frame="1">15m</button><button data-frame="4">1H</button><button data-frame="16">4H</button><button id="fitLevels">All levels</button><button id="expandChart" style="margin-left:auto">Full</button></div>
  <div class="readout"></div><div class="canvas"></div>
  <div class="tools"><button id="less" aria-label="Zoom out">−</button><button id="more" aria-label="Zoom in">+</button><button id="resetChart">Reset</button><button id="marks">Structure</button><button id="lines">EMA</button></div>
  <div class="strip"></div><div class="caption"></div>`;
  host.id='chartPane';
  host.querySelector('.canvas').append(svg);
  const tint=[colors.blue,colors.red,colors.teal,colors.teal,colors.teal];
  levels.forEach((v,i)=>{const b=document.createElement('span');b.style.color=tint[i];b.textContent=names[i]+' '+fmt(v);host.querySelector('.strip').append(b)});
  byId('fitLevels').hidden=marketOnly;
  const group=n=>{
    if(n===1)return rows;
    const bars=[];
    for(let i=0;i+n<=rows.length;i++){
      if(rows[i].t%(n*period))continue;
      const a=rows.slice(i,i+n);
      if(a.at(-1).t-a[0].t!==(n-1)*period)continue;
      bars.push({t:a[0].t,o:a[0].o,h:Math.max(...a.map(b=>b.h)),l:Math.min(...a.map(b=>b.l)),c:a.at(-1).c,v:a.reduce((sum,b)=>sum+b.v,0),avwap:a.at(-1).avwap});
    }
    let fast=bars[0]?.c,slow=fast;
    for(const b of bars){fast+=(b.c-fast)*.2;slow+=(b.c-slow)/11;b.fast=fast;b.slow=slow}
    return bars;
  };
  const series={1:rows,4:group(4),16:group(16)};
  let n=1,count=55,end=rows.length,fit=false,marks=true,emaOn=true,selected=-1,dx=1,right=1;
  const cap=(v,a,b)=>Math.max(a,Math.min(b,v));
  const stamp=t=>new Date(t).toISOString().slice(5,16).replace('T',' ');
  function paint(){
    const all=series[n],total=all.length;
    count=cap(count,Math.min(12,total),Math.min(300,total));
    end=cap(end,count,total);
    const a=all.slice(end-count,end),start=end-count;
    const W=Math.max(240,Math.round(svg.getBoundingClientRect().width)),H=host.classList.contains('full')?Math.max(270,innerHeight-235):cap(Math.round(innerHeight*.48),320,530);
    right=W-Math.max(77,Math.max(...a.map(r=>fmt(r.c).length))*6.5+10);
    const top=21,bot=H-95,base=H-24,space=24;
    dx=(right-space-5)/count;
    const x=i=>5+(i+.5)*dx;
    const prices=a.flatMap(r=>[r.l,r.h]);
    if(fit)prices.push(...levels);
    const min=Math.min(...prices),max=Math.max(...prices),span=Math.max(max-min,max*.0005);
    const lo=min-span*.09,hi=max+span*.09,y=v=>top+(hi-v)/(hi-lo)*(bot-top);
    const visible=v=>Number.isFinite(v)&&v>=lo&&v<=hi;
    svg.setAttribute('viewBox','0 0 '+W+' '+H);
    svg.setAttribute('aria-label',n*15+' minute historical candles, volume and market structure');
    svg.replaceChildren();
    function add(tag,attrs,txt,parent=svg){
      const el=document.createElementNS(svg.namespaceURI,tag);
      for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
      if(txt!=null)el.textContent=txt;
      parent.append(el);return el;
    }
    const line=(x1,y1,x2,y2,stroke,dash='',p=svg)=>add('line',{x1,y1,x2,y2,stroke,'stroke-dasharray':dash},null,p);
    const label=(x,y,t,fill=colors.muted,anchor='start',size=10)=>add('text',{x,y,fill,'font-size':size,'text-anchor':anchor,'font-family':'system-ui','font-weight':550},t);
    const rect=(x,y,width,height,fill,opacity=1,p=svg)=>add('rect',{x,y,width,height,fill,opacity},null,p);
    const clip=add('clipPath',{id:'priceWindow'});rect(0,top,right,bot-top,'white',1,clip);
    const plot=add('g',{'clip-path':'url(#priceWindow)'});
    const path=(pts,c,w,p)=>add('polyline',{points:pts.join(' '),stroke:c,fill:'none','stroke-width':w,'stroke-linejoin':'round'},null,p);
    const last=a.at(-1),signalAt=end===total&&!marketOnly;
    if(host.classList.contains('full'))label(3,11,s.market+' · '+({1:'15m',4:'1H',16:'4H'})[n]+(marketOnly?'':' · '+s.side),colors.muted);
    if(signalAt){
      for(const [v,c] of [[s.stop,tint[1]],[s.tp3,tint[2]]]){
        const l=Math.max(0,x(count-1)-Math.min(42,right*.16));
        rect(l,Math.min(y(v),y(s.entry)),right-l,Math.abs(y(v)-y(s.entry)),c,.14,plot);
      }
    }
    const tags=[];
    if(!marketOnly)levels.forEach((v,i)=>{
      if(!visible(v))return;
      line(0,y(v),right,y(v),tint[i],'5 4',plot);
      tags.push({v,i,py:y(v)});
    });
    tags.sort((a,b)=>a.py-b.py);
    tags.forEach((t,i)=>t.pos=Math.max(t.py,i?tags[i-1].pos+19:top));
    for(let i=tags.length-1;i>=0;i--)tags[i].pos=Math.min(tags[i].pos,i===tags.length-1?bot:tags[i+1].pos-19);
    for(let i=0;i<=5;i++){
      const p=hi-i*(hi-lo)/5,Y=y(p);
      line(0,Y,right,Y,'#203043','',plot);
      if(!tags.some(t=>Math.abs(t.pos-Y)<16))label(W-3,Y+4,fmt(p),colors.muted,'end',11);
    }
    const piv=PrimeChartExtras.supportResistance(all.slice(0,end));
    byId('pivots').textContent=['support','resistance'].map(k=>k.toUpperCase()+' '+(Number.isFinite(piv[k])?fmt(piv[k]):'—')).join(' · ');
    for(const [v,c] of [[piv.support,colors.teal],[piv.resistance,colors.red]])if(visible(v))line(0,y(v),right,y(v),c,'2 5',plot);
    if(!marketOnly)for(const v of [s.orh,s.orl]){
      const j=a.findIndex(r=>r.t>=s.anchor+2*period);
      if(j>=0&&visible(v))line(x(j),y(v),right,y(v),colors.muted,'3 6',plot);
    }
    const ma=a.map((r,i)=>{const j=start+i;return j<19?null:all.slice(j-19,j+1).reduce((v,r)=>v+r.v,0)/20});
    const vMax=Math.max(1,...a.map(r=>r.v),...ma);
    a.forEach((r,i)=>{
      const c=r.c>=r.o?'#36c7a2':'#fb7885',w=Math.max(.65,dx*.71);
      line(x(i),y(r.h),x(i),y(r.l),c,'',plot);
      rect(x(i)-w/2,y(Math.max(r.o,r.c)),w,Math.max(1,Math.abs(y(r.o)-y(r.c))),c,1,plot);
      const h=47*r.v/vMax;rect(x(i)-w/2,base-h,w,h,c,.62);
    });
    path(ma.flatMap((v,i)=>v===null?[]:[x(i)+','+(base-47*v/vMax)]),colors.orange,1.25,svg);
    label(3,bot+16,'VOL  ·  MA20',colors.muted);
    for(const [key,c] of [['fast',colors.blue],['slow',colors.orange],['avwap',colors.purple]]){
      if(!emaOn&&key!=='avwap')continue;
      path(a.flatMap((r,i)=>Number.isFinite(r[key])?[x(i)+','+y(r[key])]:[]),c,1.5,plot);
    }
    if(marks){
      let trend=0,prev=[null,null],used=[];
      const mark=(i,Y,txt,c)=>{
        const X=cap(x(i),19,right-20);Y=cap(Y,12,bot-3);
        if(i<0||i>=count-1||Y<15&&host.classList.contains('full')||used.some(([xx,yy])=>Math.abs(X-xx)<39&&Math.abs(Y-yy)<23))return;
        used.push([X,Y]);rect(X-18,Y-10,36,13,'#0c1420',.87);label(X,Y,txt,c,'middle',9);
      };
      for(let j=Math.max(4,start-100);j<end;j++){
        for(let k=0;k<2;k++){
          const d=k?-1:1,key=k?'l':'h',v=all[j-2][key],old=prev[k],c=k?colors.teal:colors.red;
          if(old&&!old.broken&&d*(all[j].c-old.v)>0){
            old.broken=true;
            mark(j-start,y(all[j][key])-d*19,trend===-d?'CHOCH':'BOS',k?colors.red:colors.teal);trend=d;
          }
          if([j-4,j-3,j-1,j].every(i=>d*(v-all[i][key])>0)){
            if(old&&v!==old.v)mark(j-2-start,y(v)-d*11+3,(v>old.v?'H':'L')+(k?'L':'H'),c);
            prev[k]={v,broken:false};
          }
        }
      }
    }
    if(signalAt&&n===1&&s.kind!=='chart_test'){
      const up=s.side==='LONG',Y=y(up?last.l:last.h)+(up?15:-15);
      label(x(count-1),Y+5,up?'▲':'▼',up?colors.teal:colors.red,'middle',15);
    }
    for(const t of tags){
      line(right-5,t.py,right+2,t.pos,tint[t.i]);
      rect(right+2,t.pos-8,W-right-2,16,tint[t.i],.18);
      label(W-3,t.pos+3,names[t.i]+' '+fmt(t.v),tint[t.i],'end',Math.min(10,(W-right-6)/((names[t.i].length+fmt(t.v).length+1)*.6)));
    }
    for(const i of [0,Math.floor(count/2),count-1])label(i===0?1:i===count-1?right:x(i),H-6,stamp(a[i].t).slice(n===1&&count<=96?6:0,n===1&&count<=96?11:5),colors.muted,i===0?'start':i===count-1?'end':'middle');
    const pick=selected>=0&&selected<count?selected:count-1,r=a[pick];
    if(selected===pick){
      line(x(pick),top,x(pick),base,'#98b1d1','3 3');line(0,y(r.c),right,y(r.c),'#98b1d1','3 3');
    }
    host.querySelector('.readout').textContent=stamp(r.t)+' UTC · O '+fmt(r.o)+' H '+fmt(r.h)+'\nL '+fmt(r.l)+' C '+fmt(r.c)+' V '+r.v.toLocaleString('en',{notation:'compact'});
    host.querySelector('.readout').style.whiteSpace='pre-wrap';
    host.querySelector('.caption').textContent='Closed candles · UTC · '+count+' of '+total+(n!==1?' · Entry based on 15m':'')+(end<total?' · Earlier history':'')+' · Drag to pan · Tap to inspect';
    for(const b of host.querySelectorAll('[data-frame]')){
      b.disabled=series[b.dataset.frame].length<2;
      b.setAttribute('aria-pressed',+b.dataset.frame===n);
    }
    for(const [id,v] of [['lines',emaOn],['marks',marks],['fitLevels',fit]])byId(id).setAttribute('aria-pressed',v);
    byId('fitLevels').textContent=fit?'Focus':'All levels';
    byId('expandChart').textContent=host.classList.contains('full')?'Close':'Full';
    byId('market').textContent=s.market+' / '+({1:'15m',4:'1H',16:'4H'})[n];
    for(const el of byId('legend').children||[])if(el.textContent.startsWith('EMA'))el.hidden=!emaOn;
  }
  function reset(){end=series[n].length;count=innerWidth<600?46:98;fit=false;selected=-1;paint()}
  const zoom=f=>{count=Math.round(count*f);selected=-1;paint()};
  for(const b of host.querySelectorAll('[data-frame]'))b.onclick=()=>{n=+b.dataset.frame;reset()};
  byId('less').onclick=()=>zoom(1.45);byId('more').onclick=()=>zoom(.72);
  byId('fitLevels').onclick=()=>{fit=!fit;end=series[n].length;paint()};
  byId('resetChart').onclick=reset;
  byId('marks').onclick=()=>{marks=!marks;paint()};
  byId('lines').onclick=()=>{emaOn=!emaOn;paint()};
  byId('expandChart').onclick=()=>{host.classList.toggle('full');document.body.style.overflow=host.classList.contains('full')?'hidden':'';paint()};
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&host.classList.contains('full'))byId('expandChart').click()});
  const touches=new Map();
  let initial,anchor,gap,scale;
  svg.onpointerdown=e=>{
    svg.setPointerCapture(e.pointerId);touches.set(e.pointerId,e.clientX);
    initial=e.clientX;anchor=end;scale=count;
    gap=Math.abs([...touches.values()][0]-[...touches.values()][1]);
    selected=Math.round((e.clientX-svg.getBoundingClientRect().left-5)/dx-.5);paint();
  };
  svg.onpointermove=e=>{
    if(!touches.has(e.pointerId))return;
    touches.set(e.pointerId,e.clientX);
    if(touches.size===2){
      const [a,b]=touches.values();
      if(gap>4)count=Math.round(scale*gap/Math.max(5,Math.abs(a-b)));
    }else if(Math.abs(e.clientX-initial)>4)end=anchor-Math.round((e.clientX-initial)/dx);
    else return;
    selected=-1;paint();
  };
  svg.onpointerup=svg.onpointercancel=svg.onlostpointercapture=e=>{
    touches.delete(e.pointerId);initial=[...touches.values()][0];anchor=end;
  };
  svg.repaint=paint;
  reset();
}

async function prepareSharing(signal){
  const svg=byId("plot").cloneNode(true);
  const {width,height}=svg.viewBox.baseVal;
  svg.setAttribute("width",width);
  svg.setAttribute("height",height);
  const image=new Image();
  const source=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)],{type:"image/svg+xml"}));
  const canvas=document.createElement("canvas");
  canvas.width=width*2;canvas.height=(height+188)*2;
  const ctx=canvas.getContext("2d");
  try{
    image.src=source;
    await image.decode();
    ctx.scale(2,2);
    ctx.fillStyle="#101722";ctx.fillRect(0,0,width,height+188);
    ctx.fillStyle="#edf1f5";ctx.font="bold 16px system-ui";
    ctx.fillText("PRIME TRADE ALERTS PRO",10,22);
    ctx.fillStyle=signal.side==="LONG"?colors.teal:colors.red;
    ctx.fillText(signal.market+" / 15m · CONFIRMED "+signal.side,10,47,width-20);
    ctx.fillStyle=colors.muted;ctx.font="13px system-ui";
    ctx.fillText(byId("pivots").textContent,10,69,width-20);
    ctx.fillText("EMA9 · EMA21 · AVWAP · ORH / ORL",10,89);
    ctx.drawImage(image,0,96,width,height);
    ctx.font="bold 12px system-ui";
    ctx.fillText(Array.from(byId("chartPane").querySelector(".strip").children,b=>b.textContent).join("   "),10,height+117,width-20);
    ctx.font="12px system-ui";
    ctx.fillText(byId("time").textContent,10,height+143,width-20);
    ctx.textAlign="right";ctx.fillText("No financial advice.",width-10,height+166);
  }finally{URL.revokeObjectURL(source);}
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
  if(!blob)throw Error("PNG export unavailable.");
  const file=new File([blob],"PRIME-"+signal.market.replace(/[^a-z0-9_-]/gi,"_")+".png",{type:"image/png"});
  for(const button of document.querySelectorAll("[data-share]")){
    button.disabled=false;
    button.onclick=async()=>{
      const status=byId("shareStatus");
      try{
        if(navigator.canShare?.({files:[file]})&&navigator.share){
          status.textContent="Choose "+button.dataset.share+" in the share sheet.";
          await navigator.share({files:[file]});
        }else{
          const link=document.createElement("a");
          link.href=URL.createObjectURL(file);link.download=file.name;
          document.body.append(link);link.click();link.remove();
          setTimeout(()=>URL.revokeObjectURL(link.href),5000);
          status.textContent="Attach the downloaded PNG in "+button.dataset.share+".";
        }
      }catch(error){status.textContent=error.name==="AbortError"?"Sharing cancelled.":"Image sharing failed.";}
    };
  }
}
async function openSignal(){
  const id=new URLSearchParams(location.search).get("signal");requireValue(/^[a-f0-9]{32}$/.test(id||""));
  if(new URLSearchParams(location.search).get('test')==='1'){
    let proof=new URLSearchParams(location.hash.slice(1)).get('proof');
    // History and the in-app button provide only an ID. The proof must come from this device.
    const local=await globalThis.caches?.open('prime-pair-v1').catch(()=>null);
    async function recover(){
      if(/^[a-f0-9]{48}$/.test(proof))return true;
      try{
        const saved=await (await local?.match('/pair-receipt'))?.json();
        if(saved?.expires<Date.now())await local.delete('/pair-receipt');
        if(saved?.id===id&&saved.expires>Date.now())proof=saved.proof;
      }catch{}
      if(!proof)try{
        const reg=await navigator.serviceWorker.getRegistration();
        const notes=await reg.getNotifications({tag:id});
        proof=notes.find(n=>n.data?.id===id)?.data?.proof;
      }catch{}
      return /^[a-f0-9]{48}$/.test(proof);
    }
    const route='api/test-only/'+id;
    const response=await fetch(route,{cache:'no-store'});
    if(!response.ok)throw Error('Test receipt unavailable.');
    const test=await response.json();
    requireValue(test.kind==='test');
    const status=byId('status');
    status.textContent=test.title+' · TEST ONLY · No trade. ';
    const button=document.createElement('button');
    const history=document.createElement('a');
    history.href='account.html#notifications';
    history.textContent='Open Notification History';
    function display(state){
      button.disabled=state==='receipt confirmed';
      button.textContent=button.disabled?'Receipt confirmed':'Confirm receipt';
    }
    display(test.status);
    if(!button.disabled&&!await recover()){
      status.append(document.createElement('br'),'Open this test from iPhone Notification Center. If the banner is gone, return to Markets and send one new test, then tap OPEN TEST.',document.createElement('br'));
      button.textContent='Check this device again';
    }
    button.onclick=async()=>{
      button.disabled=true;
      try{
        if(!await recover()){button.disabled=false;button.textContent='No receipt yet · Check again';return;}
        const saved=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({proof})});
        if(saved.status===403){button.textContent='Test expired or replaced · Open the latest test';return;}
        if(!saved.ok)throw Error();
        display((await saved.json()).status);
        try{
          if((await (await local?.match('/pair-receipt'))?.json())?.id===id)await local.delete('/pair-receipt');
        }catch{}
        if(proof)window.history.replaceState(null,'',location.pathname+location.search);
      }catch{button.disabled=false;button.textContent='Retry confirmation';}
    };
    status.append(button,document.createElement('br'),history);
    return;
  }
  const key=new URL("signal-cache/"+id,location.href);
  const cache=await globalThis.caches?.open("prime-confirmed-v1").catch(()=>null);
  let receipt=await cache?.match(key.href);
  if(!receipt){
    const response=await fetch("api/receipt/"+id,{cache:"no-store"});
    if(response.ok)receipt=response;
    else if(response.status===401)throw Error("Sign in to open this alert.");
  }
  if(!receipt)throw Error("This device has no saved push for this signal.");
  const s=await receipt.json();
  if(s.kind==="test"){
    byId("status").textContent=(s.title||"TEST")+" · TEST ONLY · No trade";
    return;
  }
  for(const k of ["first","candle","anchor","entry","stop","tp1","tp2","tp3","orh","orl","anchored_vwap","size_decimals"])if(typeof s[k]==="string"&&/^-?\d+(\.\d+)?(e[+-]?\d+)?$/i.test(s[k]))s[k]=Number(s[k]);
  requireValue(s.chart_id===id && Number.isSafeInteger(s.candle)&&s.candle+period<=Date.now());
  requireValue(typeof s.market==="string"&&s.market.length>0&&s.market.length<=100&&Number.isSafeInteger(s.first)&&s.first<s.candle&&s.candle%period===0);
  const historyKey=new URL("signal-cache/"+id+"/candles",location.href);
  let saved=await cache?.match(historyKey.href), rows, fallback, raw;
  if(!saved && !s.saved_rows && s.candle+period*4900<Date.now()){
    const archive=await fetch("api/receipt/"+id,{cache:"no-store"}).catch(()=>null);
    if(archive?.ok)s.saved_rows=(await archive.json()).saved_rows;
  }
  for(let attempt=0;attempt<2;attempt++){
  try{

  if(saved){raw=await saved.json();}
  else if(s.saved_rows?.length){
    raw=s.saved_rows.map(r=>({...r,s:s.market,i:"15m",T:r.t+period-1}));
    delete s.saved_rows;
  }
  else{
    const response=await fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({type:"candleSnapshot",req:{coin:s.market,interval:"15m",startTime:s.first,endTime:s.candle+period-1}})});
    if(!response.ok)throw Error("Market history is temporarily unavailable.");raw=await response.json();
  }
  requireValue(Array.isArray(raw));
  rows=raw.filter(r=>r.t>=s.first&&r.t<=s.candle).sort((a,b)=>a.t-b.t).map(r=>{
    requireValue(r.s===s.market&&r.i==="15m"&&r.T===r.t+period-1);
    return Object.fromEntries(["t","o","h","l","c","v"].map(k=>[k,Number(r[k])]));
  });
  requireValue(rows.length>=21&&rows.at(-1).t===s.candle);
  requireValue(rows.every((r,i)=>Object.values(r).every(Number.isFinite)&&r.l>0&&r.l<=Math.min(r.o,r.c)&&r.h>=Math.max(r.o,r.c)&&r.v>=0&&(!i||r.t===rows[i-1].t+period)));
  fallback=rows;
  requireValue(rows[0].t===s.first);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",digestBytes(rows))),n=>n.toString(16).padStart(2,"0")).join("");
  requireValue(hash===s.history_hash);
  break;
  }catch(error){
    if(attempt===0){saved=null;continue;}
    if(!fallback)throw error;
    return showMarket(s,fallback,"Historical candle fingerprint differs or history is incomplete.");
  }}
  try{
  if(s.kind==='early'){
    showMarket(s,rows,null);
    byId('side').textContent='EARLY SETUP · '+s.side;
    byId('status').textContent='EMA 9/21 cross · Watch only. No confirmed entry.';
    byId('exchange').hidden=true;
    return;
  }
  const demo=s.kind==="chart_test";
  byId("market").textContent=s.market+"  /  15m";byId("side").textContent=demo?"TEST ONLY · WAIT · NO TRADE":"CONFIRMED "+s.side;byId("side").className=s.side.toLowerCase();
  const stamp=new Date(s.candle+period).toISOString().replace("T"," ").slice(0,16)+" UTC";
  function updateStatus(){
    const state=Date.now()>=Number(s.expires_at||s.candle+period+60000)?"Expired":s.status;
    byId("time").textContent=[stamp,s.quality&&s.quality+"/10",state].filter(Boolean).join(" · ");
  }
  updateStatus();
  if(demo){
    byId("time").textContent=stamp+" · Historical test · 7/10";
    document.querySelectorAll("[data-share]").forEach(b=>b.hidden=true);
    byId("exchange").hidden=true;
    byId("status").textContent="TEST ONLY · Historical WAIT preview. No executable entry.";
  }
  if(s.expires_at>Date.now())setTimeout(updateStatus,s.expires_at-Date.now()+10);
  for(const [name,color] of [["EMA9",colors.blue],["EMA21",colors.orange],["AVWAP",colors.purple],["ORH / ORL",colors.muted]]){
    const label=document.createElement("span");label.textContent=name;label.style.color=color;byId("legend").append(label);
  }
  document.querySelector("main").hidden=false;
  draw(s,rows); }catch(error){return showMarket(s,rows,"Trade levels or opening-range calculations did not match the saved signal.");}
  if(s.kind==="chart_test"){
    byId("status").hidden=false;
    window.addEventListener("resize",()=>draw(s,rows));
    return;
  }
  byId("status").hidden=true;
  byId("exchange").href="https://app.hyperliquid.xyz/trade/"+encodeURIComponent(s.market);
  prepareSharing(s).catch(()=>{byId("shareStatus").textContent="Chart image export unavailable.";});
  if(cache&&!saved)await cache.put(historyKey.href,new Response(JSON.stringify(raw))).catch(()=>{});
  window.addEventListener("resize",()=>draw(s,rows));
}
function retryChart(){
  const button=document.createElement("button");
  button.textContent="Retry verification";
  button.style.cssText="display:block;margin-top:12px;padding:10px;font:inherit";
  button.onclick=()=>location.reload();
  byId("status").append(button);
  const login=document.createElement("a");
  const id=new URLSearchParams(location.search).get("signal");
  login.href="account.html#notifications"+(/^[a-f0-9]{32}$/.test(id||"")?"="+id:"");
  login.textContent=" Sign in to notification history";
  byId("status").append(login);
}
function showMarket(s,rows,reason="Signal verification failed."){
  const market={market:s.market,anchor:Infinity};
  const render=()=>draw(market,rows.map(({t,o,h,l,c,v})=>({t,o,h,l,c,v})),true);
  byId("status").textContent="Historical candles only. Signal unverified. Trade levels hidden. "+reason;
  if(reason)retryChart();
  byId("market").textContent=s.market+" / 15m";
  byId("side").textContent="MARKET HISTORY";
  byId("side").className="";
  byId("legend").textContent="EMA9 · EMA21";
  byId("time").textContent=new Date(s.candle+period).toISOString().slice(0,16).replace("T"," ")+" UTC";
  byId("plot").setAttribute("aria-label","Historical candles without trade levels");
  document.querySelectorAll("[data-share]").forEach(b=>b.hidden=true);
  byId("exchange").href="https://app.hyperliquid.xyz/trade/"+encodeURIComponent(s.market);
  document.querySelector("main").hidden=false;
  render();
  const live=document.createElement("p");live.setAttribute("role","status");live.textContent="Live reference price: loading…";byId("pivots").after(live);
  async function refreshPrice(){try{const body={type:"allMids"};if(s.market.includes(":"))body.dex=s.market.split(":")[0];const response=await fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),cache:"no-store"});if(!response.ok)throw Error();const mids=await response.json(),p=Number(mids[s.market]);if(!Number.isFinite(p)||p<=0)throw Error();live.textContent="Live reference price: "+p+" · "+new Date().toISOString().slice(11,19)+" UTC (not a verified entry)";}catch{live.textContent="Live reference price unavailable";}}
  refreshPrice();setInterval(refreshPrice,30000);
  if(reason)setTimeout(()=>{if(!document.hidden)location.reload();},60000);
  window.addEventListener("resize",render);
}
openSignal().catch(e=>{document.querySelector("main").hidden=true;byId("status").hidden=false;byId("status").textContent=e.message;retryChart();});
