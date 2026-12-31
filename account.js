'use strict';
const el=id=>document.getElementById(id);
const labels={
 en:['Signal ledger','Account','Password','Sign in','Refresh','Sign out','Trading can result in loss of capital. Research only. No automatic trading or charges.','No verified closed outcomes','Sign in required'],
 am:['የምልክቶች ታሪክ','መለያ','የይለፍ ቃል','ግባ','አድስ','ውጣ','ግብይት ኪሳራ ሊያስከትል ይችላል። ለጥናት ብቻ። ራስ ሰር ግብይትና ክፍያ የለም።','የተረጋገጠ የመዝጊያ ውጤት የለም','በመለያዎ ይግቡ'],
 ti:['ታሪኽ ምልክታት','መለለዪ','መሕለፊ ቃል','እቶ','ኣሐድስ','ውጻእ','ንግዲ ክሳራ ከስዕብ ይኽእል። ንመጽናዕቲ ጥራይ። ኣውቶማቲካዊ ንግድን ክፍሊትን የለን።','ዝተረጋገጸ ውጽኢት የለን','ብመለለዪኹም እተዉ']};
const words=()=>labels[el('language').value];
let timer,version=0;
async function notifications(before){
 const current=version;
 const target=el('receipts');
 if(!before)target.replaceChildren();
 try{
  const data=await request('notifications'+(before?'?before='+encodeURIComponent(before):''));
  if(current!==version)return;
  for(const event of data.events){
   const link=document.createElement('a');
   link.href=event.signal.kind==='test'?'confirmed.html?test=1&signal='+encodeURIComponent(event.id):'confirmed.html?signal='+encodeURIComponent(event.id);
   link.textContent=[new Date(event.at*1000).toISOString(),event.signal.kind==='test'?(event.signal.title||'TEST ONLY'):
     event.signal.kind==='chart_test'?event.signal.title:(event.signal.kind==='early'?'EARLY SETUP · ':'CONFIRMED ENTRY · ')+event.signal.market+' '+event.signal.side,event.status].join(' · ');
   target.append(link,document.createElement('br'));
  }
  if(!target.childElementCount)target.textContent='No saved notifications.';
  el('older').hidden=!data.before;
  el('older').onclick=()=>notifications(data.before);
 }catch{
  if(current===version)target.textContent='Notification history unavailable.';
 }
}
el('notifications').ontoggle=()=>{if(el('notifications').open)notifications();};
function reset(){
 el('receipts').replaceChildren();el('older').hidden=true;el('notifications').open=false;
 el("change").reset();
 el("recover").reset();el("generate").reset();el("secret").textContent='';
 el("forgot").hidden=false;
 clearTimeout(timer);
 el('panel').hidden=true;el('login').hidden=false;el('rows').replaceChildren();
 for(const k of ['stats','health','summary','status'])el(k).textContent='';
}
async function request(path,data){
 const res=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'});
 if(!res.ok)throw Error(res.status===401?words()[8]:res.status===429?tr('Too many attempts. Wait one minute.','አንድ ደቂቃ ይጠብቁ።','ሓደ ደቒቕ ተጸበዩ።'):tr('Service unavailable','አገልግሎቱ አይገኝም','ኣገልግሎት የለን'));
 return res.json();
}
async function show(){
 const n=++version;
 try{
  const d=await request('dashboard');
  if(n!==version)return;
  reset();el('forgot').hidden=true;el('login').hidden=true;el('panel').hidden=false;
  el('access').textContent=d.access.expires?'Preview ends '+new Date(d.access.expires*1000).toLocaleString():'Invitation access · No recurring charges';
  const receipt=/^#notifications=([a-f0-9]{32})$/.exec(location.hash);
  if(receipt){location.replace("confirmed.html?signal="+receipt[1]);return;}
  if(location.hash==='#notifications')el('notifications').open=true;
  const s=d.scans[0],p=d.performance;
  el('health').textContent=s?(Date.now()/1000-s.at>180?'STALE · ':'')+(s.dry?'DRY RUN':'Scanner')+' · '+s.markets+' eligible · '+(s.deferred??'unknown')+' deferred · '+new Date(s.at*1000).toLocaleString():'No scanner evidence';
  el('summary').textContent=p.closed?p.closed+' simulated closes':words()[7];
  el('stats').textContent=p.closed?p.wins+' wins · '+p.losses+' losses · Net '+p.net_r.toFixed(2)+' R · Costs '+p.cost_r.toFixed(2)+' R · Max drawdown '+p.max_drawdown_r.toFixed(2)+' R':'';
  for(const e of d.provider_accepted){
   const card=document.createElement('article');
   card.textContent=[e.symbol+' · '+e.side+' · '+new Date(e.confirmed_at??e.at*1000).toISOString()+(e.quality?' · '+e.quality+'/10 · '+e.status:''),'Entry '+e.entry+' · SL '+e.stop,'TP1 '+e.tp1+' · TP2 '+e.tp2+' · TP3 '+e.tp3,e.replay?.outcome.status||'Pending'].join('\n');
   if(/^[a-f0-9]{32}$/.test(e.chart_id)){
     const link=document.createElement('a');
     link.href='confirmed.html?signal='+e.chart_id;
     link.textContent='Open confirmation';
     card.append(document.createElement('br'),link);
   }
   el('rows').append(card);
  }
  timer=setTimeout(function tick(){if(el('notifications').open||el('change').parentElement.open){timer=setTimeout(tick,60000);}else show();},60000);
 }catch(e){if(n===version){reset();el('status').textContent=e.message;}}
}
el('language').onchange=()=>{
 document.documentElement.lang=el('language').value;
 try{localStorage.setItem('primeAiLanguage',document.documentElement.lang);}catch{}
 for(const [id,str] of Object.entries(extra))el(id).textContent=str[langIndex()];

 ['title','userLabel','passLabel','submit','refresh','logout','risk'].forEach((k,i)=>el(k).textContent=words()[i]);show();
};
el('login').onsubmit=async e=>{
 e.preventDefault();version++;
 try{await request('login',{name:el('user').value,password:el('pw').value});await show();}
 catch(e){el('status').textContent=e.message;}finally{el('pw').value='';}
};
el('refresh').onclick=show;
el('logout').onclick=async()=>{
 version++;reset();
 try{await request('logout',{});}catch(e){el('status').textContent='Sign-out unverified. Close the browser and clear site data.';}
};
window.addEventListener('pagehide',()=>{version++;reset();});
window.addEventListener('pageshow',show);

el('change').onsubmit=async e=>{
 e.preventDefault();
 version++;
 try{
  await request('password',{password:el('old').value,new:el('new').value});
  reset();el('status').textContent=tr('Password updated. Sign in again.','የይለፍ ቃሉ ተቀይሯል። እንደገና ይግቡ።','መሕለፊ ቃል ተቐይሩ። ዳግማይ እተዉ።');
 }catch(error){el('status').textContent=tr('Check your password and session.','የይለፍ ቃሉን ያረጋግጡ።','መሕለፊ ቃል ኣረጋግጹ።');}
 finally{el('change').reset();}
};
const langIndex=()=>Math.max(0,['en','am','ti'].indexOf(el('language').value));
const tr=(...a)=>a[langIndex()];
const current=['Current password','የአሁኑ የይለፍ ቃል','ሕጂ ዘሎ መሕለፊ ቃል'];
const nextPassword=['New password · 14–128 characters','አዲስ የይለፍ ቃል · 14–128 ፊደላት','ሓድሽ መሕለፊ ቃል · 14–128 ፊደላት'];
const extra={
 help:['Recover account','መለያ መመለሻ','መለለዪ ምምላስ'],
 accountName:['Account','መለያ','መለለዪ'],
 tokenLabel:['Recovery code','የመመለሻ ኮድ','ናይ ምምላስ ኮድ'],
 reLabel:nextPassword,newLabel:nextPassword,curLabel:current,confirm:current,
 resetBtn:['Reset password','የይለፍ ቃል ቀይር','መሕለፊ ቃል ቀይር'],
 settings:['Account settings · Preview · Billing off','የመለያ ቅንብሮች · ክፍያ የለም','ቅጥዕታት መለለዪ · ክፍሊት የለን'],
 update:['Change password and sign out everywhere','የይለፍ ቃል ቀይርና ከሁሉም ውጣ','መሕለፊ ቃል ቀይርን ካብ ኩሉ ውጻእን'],
 createCode:['Replace recovery code · 90 days','አዲስ የመመለሻ ኮድ · 90 ቀናት','ሓድሽ ናይ ምምላስ ኮድ · 90 መዓልቲ']
};
el('generate').onsubmit=async e=>{
 e.preventDefault();const n=++version;
 try{
  const data=await request('code',{password:el('confirmPw').value});
  if(n===version)el('secret').textContent=tr('Save privately. Single use. ','በግል ያስቀምጡ። ለአንድ ጊዜ ብቻ። ','ብሕታዊ ጌርኩም ኣቐምጡ። ንሓደ ግዜ ጥራይ። ')+data.code;
 }catch(err){el('secret').textContent=err.message;}finally{el('generate').reset();}
};
el('recover').onsubmit=async e=>{
 e.preventDefault();version++;
 try{
  await request('recover',{name:el('reUser').value,code:el('token').value.trim(),password:el('replacement').value});
  reset();el('forgot').open=false;el('status').textContent=words()[3];
 }catch{el('status').textContent=tr('Check the code and account.','ኮዱንና መለያውን ያረጋግጡ።','ኮድን መለለይን ኣረጋግጹ።');}
 finally{el('recover').reset();}
};
try{const lang=localStorage.getItem('primeAiLanguage');if(['am','ti'].includes(lang)){el('language').value=lang;el('language').onchange();}}catch{}
