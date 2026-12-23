'use strict';
const el=id=>document.getElementById(id);
const labels={
 en:['Signal ledger','Account','Password','Sign in','Refresh','Sign out','Trading can result in loss of capital. Research only. No automatic trading or charges.','No verified closed outcomes','Sign in required'],
 am:['የምልክቶች ታሪክ','መለያ','የይለፍ ቃል','ግባ','አድስ','ውጣ','ግብይት ኪሳራ ሊያስከትል ይችላል። ለጥናት ብቻ። ራስ ሰር ግብይትና ክፍያ የለም።','የተረጋገጠ የመዝጊያ ውጤት የለም','በመለያዎ ይግቡ'],
 ti:['ታሪኽ ምልክታት','መለለዪ','መሕለፊ ቃል','እቶ','ኣሐድስ','ውጻእ','ንግዲ ክሳራ ከስዕብ ይኽእል። ንመጽናዕቲ ጥራይ። ኣውቶማቲካዊ ንግድን ክፍሊትን የለን።','ዝተረጋገጸ ውጽኢት የለን','ብመለለዪኹም እተዉ']};
const words=()=>labels[el('language').value];
let timer,version=0;
function reset(){
 el("change").reset();
 clearTimeout(timer);
 el('panel').hidden=true;el('login').hidden=false;el('rows').replaceChildren();
 for(const k of ['stats','health','summary','status'])el(k).textContent='';
}
async function request(path,data){
 const res=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'});
 if(!res.ok)throw Error(res.status===401?words()[8]:res.status===429?'Too many attempts. Wait one minute.':'Service unavailable');
 return res.json();
}
async function show(){
 const n=++version;
 try{
  const d=await request('dashboard');
  if(n!==version)return;
  reset();el('login').hidden=true;el('panel').hidden=false;
  el('access').textContent=d.access.expires?'Preview ends '+new Date(d.access.expires*1000).toLocaleString():'Invitation access · No recurring charges';
  const s=d.scans[0],p=d.performance;
  el('health').textContent=s?(Date.now()/1000-s.at>180?'STALE · ':'')+(s.dry?'DRY RUN':'Scanner')+' · '+s.markets+' eligible · '+(s.deferred??'unknown')+' deferred · '+new Date(s.at*1000).toLocaleString():'No scanner evidence';
  el('summary').textContent=p.closed?p.closed+' simulated closes':words()[7];
  el('stats').textContent=p.closed?p.wins+' wins · '+p.losses+' losses · Net '+p.net_r.toFixed(2)+' R · Costs '+p.cost_r.toFixed(2)+' R · Max drawdown '+p.max_drawdown_r.toFixed(2)+' R':'';
  for(const e of d.provider_accepted){
   const card=document.createElement('article');
   card.textContent=[e.symbol+' · '+e.side+' · '+new Date(e.at*1000).toISOString(),'Entry '+e.entry+' · SL '+e.stop,'TP1 '+e.tp1+' · TP2 '+e.tp2+' · TP3 '+e.tp3,e.replay?.outcome.status||'Pending'].join('\n');
   el('rows').append(card);
  }
  timer=setTimeout(()=>{if(el('change').parentElement.open){timer=setTimeout(show,60000);}else show();},60000);
 }catch(e){if(n===version){reset();el('status').textContent=e.message;}}
}
el('language').onchange=()=>{
 document.documentElement.lang=el('language').value;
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
  reset();el('status').textContent='Password updated. Sign in again.';
 }catch(error){el('status').textContent='Password change failed. Check your current password and session.';}
 finally{el('change').reset();}
};
