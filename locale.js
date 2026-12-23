'use strict';
(()=>{
 const lang=document.getElementById('uiLang');
 const lab=document.getElementById('lab');
 const words=[
  ['capital','የሂሳብ ቀሪ · USD','ቀሪ ሕሳብ · USD'],
  ['riskInput','አደጋ · %','ሓደጋ · %'],
  ['entryInput','የመግቢያ ዋጋ','ዋጋ መእተዊ'],
  ['stopInput','የኪሳራ ገደብ','ደረት ክሳራ'],
  ['costInput','የመግቢያና መውጫ ወጪ · bps','ወጻኢ መእተውን መውጽእን · bps'],
  ['instrument','የገበያ ዓይነት','ዓይነት ዕዳጋ'],
  ['contract','CME · ዋጋ ያስገቡ','CME · ዋጋ የእትዉ'],
  ['pointValue','በአንድ ነጥብ · USD','ንሓደ ነጥቢ · USD'],
  ['audioCue','የማንቂያ ድምፅ','ድምጺ መጠንቀቕታ'],
  ['haptic','ለተረጋገጠ ምልክት ንዝረት','ንዝተረጋገጸ ምልክት ምንቅጥቃጥ']
 ].map(([id,am,ti])=>{
  const n=Array.from(document.getElementById(id).parentNode.childNodes).find(n=>n.nodeType===3&&n.data.trim());
  return [n,{en:n.data,am,ti}];
 });
 const heading=lab.querySelector('strong');
 const status=document.getElementById('serverStatus');
 const choose=(en,am,ti)=>({en,am,ti})[lang.value]||en;
 function update(){
  for(const [n,t] of words) n.data=t[lang.value];
  heading.textContent=choose('System health','የስርዓቱ ሁኔታ','ኩነታት ስርዓት');
  status.textContent=choose('Checking scanner…','በማረጋገጥ ላይ…','ይረጋገጽ ኣሎ…');
  refresh();
 }
 async function refresh(){
  try{
   const res=await fetch('/api/health',{cache:'no-store',signal:AbortSignal.timeout(7000)});
   if(!res.ok)throw Error();
   const {scan}=await res.json();
   if(!scan)throw Error();
   const age=Date.now()/1000-scan.at;
   status.textContent=[
    scan.dry?choose('Simulation','ሙከራ','ፈተና'):'Scanner',
    age<0||age>180?choose('Stale','ያረጀ መረጃ','ዝኣረገ ሓበሬታ'):new Date(scan.at*1000).toLocaleTimeString(),
    scan.markets+choose(' eligible',' ገበያዎች',' ዕዳጋታት'),
    scan.deferred+choose(' deferred',' የተላለፉ',' ዝተሰጋገሩ')
   ].join(' · ');
  }catch{status.textContent=choose('Scanner status unavailable','የስካነሩ ሁኔታ አልታወቀም','ኩነታት ስካነር ኣይተፈልጠን');}
 }
 lang.addEventListener('change',update);
 document.getElementById('primeAiLanguage').addEventListener('change',update);
 update();
 setInterval(()=>{if(!document.hidden&&lab.open)refresh();},60000);
})();
