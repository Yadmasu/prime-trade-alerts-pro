// Research only. No access to signal state, storage, network or notifications.
(function(){
'use strict';
const types=['ABCD','Elliott 1–5','Elliott ABC','Double Top','Double Bottom',
  'Head & Shoulders','Inverse Head & Shoulders','Triangle','Wedge','Bull Flag','Bear Flag','Gartley','Bat','Butterfly','Crab'];

// Small local k-nearest-neighbor classifier. Hand-labelled synthetic examples,
// mirrored to start at a low. Distances measure shape, never odds of success.
const samples={
  abcd:[[0,10,4,14],[0,10,3,13],[0,10,5,15]],
  double:[[0,10,3,10],[0,10,5,10],[0,10,7,10]],
  head:[[0,10,5,14,5,10],[0,10,4,16,4,10],[0,10,6,13,6,10]],
  impulse:[[0,10,4,21,15,26],[0,10,6,22,17,28],[0,10,5,17,13,22]],
  triangle:[[0,10,2,8,4,6],[0,10,1,9,2,8],[0,10,2,10,4,10],
    [0,10,3,10,6,10],[0,10,0,8,0,6],[0,10,0,7,0,4]],
  wedge:[[0,10,4,12,8,14],[0,10,5,12,10,14],[0,10,-2,6,-4,2],[0,10,-2,5,-4,0]],
  flag:[[0,10,7,9,6,8],[0,10,8,9,7,8],[0,10,7,9.5,6.5,9]],
  none:[[0,10,1,16],[0,10,6,8],[0,10,3,7],[0,10,8,20],
    [0,10,0,10,0,10],[0,10,2,15,1,20],[0,10,8,14,2,9],[0,10,3,8,1,12]]
};
function classify(x){
  const neighbors=[];
  for(const [name,examples] of Object.entries(samples)){
    for(const row of examples){
      if(row.length!==x.length)continue;
      const distance=Math.sqrt(row.slice(2).reduce((sum,v,i)=>sum+(v-x[i+2])**2,0)/(x.length-2));
      neighbors.push({name,distance});
    }
  }
  const top=neighbors.sort((a,b)=>a.distance-b.distance).slice(0,3);
  const best=top[0];
  if(best.distance<=2.3 && top.filter(n=>n.name===best.name).length>=2)return best.name;
}
function pivots(bars){
  const out=[];
  for(let i=2;i<bars.length-2;i++){
    const b=bars[i],near=[bars[i-2],bars[i-1],bars[i+1],bars[i+2]];
    const high=near.every(n=>n.h<b.h),low=near.every(n=>n.l>b.l);
    if(high===low)continue;
    const p={i,t:b.t,v:high?b.h:b.l,high},last=out.at(-1);
    if(last?.high===high){
      if(high?p.v>last.v:p.v<last.v)out[out.length-1]=p;
    }else out.push(p);
  }
  return out;
}
function shape(p){
  const sign=p[0].high?-1:1,unit=(p[1].v-p[0].v)/10;
  const x=p.map(q=>(q.v-p[0].v)/unit);
  const [a,b,c,d,e,f]=x,kind=classify(x);
  const gaps=p.slice(1).map((q,i)=>q.i-p[i].i);
  if(Math.min(...gaps)<2||Math.max(...gaps)>5*Math.min(...gaps))return;
  const result=(type,labels,dir,level,stop,height,edges=[])=>({
    type:types[type],labels:labels.split(' '),p,dir:dir*sign,
    level:p[0].v+unit*level,stop:p[0].v+unit*stop,
    height:Math.abs(unit)*height,edges
  });
  if(kind==='double'&&c>=1&&c<=7.5&&Math.abs(d-b)<=.15*(b-c))
    return result(sign>0?3:4,'· 1 N 2',-1,c,Math.max(b,d),b-c);
  if(kind==='abcd'&&c>=2.1&&c<=5.1&&Math.abs(d-c-10)<=1.4&&
     gaps[2]/gaps[0]>=.5&&gaps[2]/gaps[0]<=2)
    return result(0,'A B C D',-1,b,d,b-c);
  if(kind==='head'&&c>0&&Math.abs(c-e)<=1.2&&Math.abs(b-f)<=1.2&&d>Math.max(b,f)+2)
    return result(sign>0?5:6,'· L N1 H N2 R',-1,Math.min(c,e),d,d-(c+e)/2,[[2,4]]);
  if(kind==='impulse'&&c>0&&c<8&&e>b&&f>d&&d-c>=Math.min(b-a,f-e)&&d-e>=2)
    return result(1,'0 1 2 3 4 5',-1,e,f,.382*f);
  if(!['triangle','wedge','flag'].includes(kind))return;
  const edge=(i,j,k)=>x[i]+(x[j]-x[i])*(p[k].i-p[i].i)/(p[j].i-p[i].i);
  const upper=edge(1,5,3),lower=edge(0,4,2);
  if(Math.abs(upper-d)>.8)return;
  const slopeH=(f-b)/(p[5].i-p[1].i),slopeL=(e-c)/(p[4].i-p[2].i);
  if(kind==='flag'&&c>=5&&e>=5&&f<d&&d<b&&e<c&&
     Math.abs(slopeH-slopeL)*gaps[2]<.45&&gaps[0]<=2*Math.max(...gaps.slice(1)))
    return result(sign>0?9:10,'P 1 2 3 4 5',1,f,e,10,[[1,5],[2,4]]);
  if(Math.abs(lower-c)>.8||f-e<1||f-e>8.5||slopeH>=slopeL)return;
  const edges=[[0,4],[1,5]],labels='1 2 3 4 5 6';
  if(kind==='triangle'&&e>=-.4&&f<=10.4)
    return [result(7,labels,1,f,e,10,edges),result(7,labels,-1,e,f,10,edges)];
  if(kind==='wedge'&&e*(f-b)>0&&Math.min(Math.abs(e),Math.abs(f-b))>1)
    return result(8,labels,e>0?-1:1,e>0?e:f,e>0?f:e,10,edges);
}
// Harmonic candidates use confirmed alternating pivots and ratio tolerances.
function harmonic(p){
  const [X,A,B,C,D]=p;
  const xa=Math.abs(A.v-X.v),ab=Math.abs(B.v-A.v),bc=Math.abs(C.v-B.v),cd=Math.abs(D.v-C.v);
  if(!xa||!ab||!bc)return;
  const dir=A.v>X.v?1:-1, b=ab/xa,c=bc/ab,d=Math.abs(D.v-A.v)/xa,e=cd/bc;
  if(dir*(B.v-X.v)<=0||dir*(C.v-A.v)>=0||dir*(D.v-B.v)>=0||c<.382||c>.886)return;
  const near=(v,n,t=.04)=>Math.abs(v-n)<=t;
  let type;
  if(near(b,.618)&&near(d,.786)&&e>=1.13&&e<=1.618)type='Gartley';
  else if(b>=.382&&b<=.5&&near(d,.886)&&e>=1.618&&e<=2.618)type='Bat';
  else if(near(b,.786)&&d>=1.23&&d<=1.618&&e>=1.618&&e<=2.618)type='Butterfly';
  else if(b>=.382&&b<=.618&&near(d,1.618)&&e>=2.24&&e<=3.618)type='Crab';
  if(!type)return;
  const level=C.v,stop=D.v,height=Math.abs(C.v-D.v)*.618;
  return {type,labels:['X','A','B','C','D'],p,dir,level,stop,height,edges:[]};
}
function detect(bars,enabled=types){
  if(!Array.isArray(bars)||bars.length<12||!enabled.length)return [];
  bars=bars.slice(-180);
  if(bars.some((b,i)=>!b||![b.t,b.o,b.h,b.l,b.c].every(Number.isFinite)||
    b.l<=0||b.h<Math.max(b.o,b.c)||b.l>Math.min(b.o,b.c)||i&&bars[i-1].t>=b.t))return [];
  const swings=pivots(bars),matches=[];
  const noise=bars.slice(-20).reduce((s,b)=>s+b.h-b.l,0)/Math.min(20,bars.length);
  for(let end=swings.length;end>=4;end--){
    const last=swings[end-1];
    if(bars.length-last.i>16)break;
    for(const count of [9,6,5,4]){
      if(count>end)continue;
      const p=swings.slice(end-count,end);
      if(p.slice(1).some((q,i)=>Math.abs(q.v-p[i].v)<1.5*noise))continue;
      let candidate;
      if(count===9){
        const impulse=shape(p.slice(0,6)),correction=shape(p.slice(5));
        if(impulse?.type!==types[1]||correction?.type!==types[0])continue;
        const depth=(p[5].v-last.v)/(p[5].v-p[0].v);
        if(depth<.23||depth>.79)continue;
        candidate={...correction,type:types[2],p,labels:'0 1 2 3 4 5 A B C'.split(' '),
          level:p[7].v,height:Math.abs(p[5].v-p[7].v)};
      }else candidate=count===5?harmonic(p):shape(p);
      for(const m of [candidate].flat()){
        if(!m||!enabled.includes(m.type)||matches.some(n=>n.type===m.type))continue;
        const {level,stop,dir,height}=m,target=level+dir*height;
        if(target<=0||dir*(level-stop)<=0)continue;
        const tail=bars.slice(last.i+1);
        if(tail.some(b=>dir*(b.c-stop)<=0||dir*((dir>0?b.h:b.l)-target)>=0))continue;
        const confirmed=dir*(tail.at(-1).c-level)>0;
        if(!confirmed&&tail.some(b=>dir*(b.c-level)>0))continue;
        // Symmetric triangles have no preferred breakout before a close outside.
        if(Array.isArray(candidate)&&!confirmed){
          if(m!==candidate[0]||tail.some(b=>b.c<=stop))continue;
          m.other=stop-dir*height;
          if(m.other<=0)continue;
        }
        matches.push({...m,target,confirmed});
      }
    }
  }
  return matches.sort((a,b)=>Number(b.confirmed)-Number(a.confirmed)||b.p.at(-1).t-a.p.at(-1).t);
}
if(typeof module==='object'){module.exports={detect,types,harmonic};return;}

const byId=id=>document.getElementById(id);
const toggle=byId('patternToggle'),panel=byId('patternPanel'),options=byId('patternOptions'),
      summary=byId('patternSummary'),picker=byId('patternPicker');
let source,primitive,enabled=false;
for(const type of types){
  const label=document.createElement('label'),input=document.createElement('input');
  input.type='checkbox';input.checked=true;input.value=type;
  label.append(input,type);options.append(label);
}
function detach(){
  if(primitive)source.series.detachPrimitive(primitive);
  primitive=null;
}
function overlay(m){
  const {chart,series,bars}=source;
  const view={zOrder:()=> 'top',renderer:()=>({draw:target=>target.useMediaCoordinateSpace(({context:c,mediaSize:size})=>{
    const scale=chart.timeScale(),y=v=>series.priceToCoordinate(v);
    const pts=m.p.map(q=>[scale.timeToCoordinate(Math.floor(q.t/1000)),y(q.v)]);
    if(pts.some(pair=>pair.some(v=>v==null)))return;
    const color=m.confirmed?'#50e3c2':'#ffca69';
    c.save();c.lineWidth=1.6;c.font='bold 11px system-ui';c.textAlign='center';
    function line(a,b,ink,dash=[]){
      c.strokeStyle=ink;c.setLineDash(dash);c.beginPath();c.moveTo(...a);c.lineTo(...b);c.stroke();
    }
    function tag(x,h,txt,ink){
      const w=c.measureText(txt).width+8;
      c.fillStyle='#101923';c.fillRect(x-w/2,h-9,w,17);
      c.fillStyle=ink;c.fillText(txt,x,h+4);
    }
    for(let i=1;i<pts.length;i++)line(pts[i-1],pts[i],color);
    for(const [a,b] of m.edges)line(pts[a],pts[b],'#b7caff');
    const anchor=scale.timeToCoordinate(Math.floor(bars.at(-1).t/1000));
    const levels=[[m.level,'C','#87bcff'],[m.stop,'×','#ff909e'],[m.target,'T?','#c3a5ff']];
    if(m.other)levels.push([m.other,'T?','#c3a5ff']);
    for(const [v,name,ink] of levels){
      const h=y(v),projection=name==='T?';
      line([pts[0][0],h],[size.width,h],ink,projection?[5,5]:[2,4]);
      if(projection)line([anchor,y(bars.at(-1).c)],[anchor+4*scale.options().barSpacing,h],ink,[5,4]);
      const caption=name+' '+source.format.format(v);
      const width=c.measureText(caption).width;
      tag(size.width-width/2-6,Math.min(size.height-10,Math.max(10,h)),caption,ink);
    }
    pts.forEach(([x,h],i)=>tag(x,Math.max(10,Math.min(size.height-10,h+(m.p[i].high?-15:15))),m.labels[i],color));
    c.restore();
  })})};
  let redraw;
  return {
    attached({requestUpdate}){redraw=requestUpdate;redraw();},
    detached(){redraw?.();},
    paneViews:()=>[view],
    autoscaleInfo:(from,to)=>{
    const start=chart.timeScale().timeToIndex?.(Math.floor(m.p[0].t/1000))??Math.max(0,bars.length-180)+m.p[0].i;
    if(to<start||from>bars.length+4)return null;
    const values=[m.level,m.stop,m.target,m.other??m.target];
    return {priceRange:{minValue:Math.min(...values),maxValue:Math.max(...values)}};
  }};
}
function refresh(){
  detach();
  toggle.setAttribute('aria-pressed',String(enabled));
  toggle.textContent='AI Patterns · '+(enabled?'On':'Off');
  panel.hidden=!enabled;
  if(!enabled)return;
  const lang=byId('uiLang').value;
  const t=(en,am,ti)=>lang==='am'?am:lang==='ti'?ti:en;
  const chosen=[...options.querySelectorAll(':checked')].map(i=>i.value);
  const durations={'1m':60000,'5m':300000,'15m':900000,'30m':1800000,'1h':3600000,'3h':10800000,'4h':14400000,'1d':86400000};
  const duration=source&&durations[source.tf.toLowerCase()];
  const matches=source&&duration?detect(source.bars.filter(b=>b.t+duration<=Date.now()),chosen):[];
  const prior=picker.value;
  picker.replaceChildren();
  for(const item of matches)picker.add(new Option(item.type,item.type));
  picker.hidden=matches.length<2;
  if(matches.some(item=>item.type===prior))picker.value=prior;
  const m=matches.find(item=>item.type===picker.value);
  if(!m){
    summary.textContent=!source?t('Waiting for interactive chart','ቻርቱን በመጠበቅ ላይ','ቻርት ይጽበ ኣሎ'):
      !chosen.length?t('Select a pattern','ፓተርን ምረጥ','ፓተርን ምረጽ'):
      t('No valid pattern','የተሟላ ቅርጽ አልተገኘም','ዝሰማማዕ ቅርጺ ኣይተረኽበን');
    return;
  }
  const fmt=v=>source.format.format(v);
  const side=m.dir>0?t('above','በላይ','ንላዕሊ'):t('below','በታች','ንታሕቲ');
  const state=m.confirmed?t('Confirmed','ተረጋግጧል','ተረጋጊጹ'):t('Developing','በመፈጠር ላይ','ይቕረጽ ኣሎ');
  const reasons=[
    ['AB and CD are similar in length.','የAB እና CD ርዝመት ይቀራረባል።','ንውሓት ABን CDን ይቀራረብ።'],
    ['Wave 4 stays outside wave 1.','ሞገድ 4 ወደ ሞገድ 1 ክልል አልገባም።','ማዕበል 4 ናብ ክልል ማዕበል 1 ኣይኣተወን።'],
    ['Three corrective legs follow five waves.','ከአምስት ሞገዶች በኋላ ሦስት የእርማት እንቅስቃሴዎች ታይተዋል።','ድሕሪ ሓሙሽተ ማዕበላት ሰለስተ ናይ መአረምታ ምንቅስቓሳት ተራእዮም።'],
    ['Two peaks sit near the same price.','ሁለቱ ጫፎች በተቀራራቢ ዋጋ ላይ ናቸው።','ክልቲኦም ጫፋት ተመሳሳሊ ዋጋ ኣለዎም።'],
    ['Two lows sit near the same price.','ሁለቱ ዝቅተኛ ዋጋዎች ይቀራረባሉ።','ክልቲኦም ትሑታት ዋጋታት ይቀራረቡ።'],
    ['The head extends beyond both shoulders.','ራሱ ከሁለቱ ትከሻዎች አልፏል።','እቲ ርእሲ ካብ ክልቲኡ መንኩብ ሓሊፉ።'],
    ['The range is narrowing.','የዋጋው ክልል እየጠበበ ነው።','ክልል ዋጋ እናጸበበ እዩ።'],
    ['A narrow pullback follows a sharp move.','ከፈጣን ለውጥ በኋላ ዋጋው በጥቂቱ ተመልሷል።','ድሕሪ ቅልጡፍ ለውጢ ዋጋ ብቑሩብ ተመሊሱ።']
  ];
  const reason=types.indexOf(m.type)>=11?t('XABCD Fibonacci ratios match the candidate pattern.','የXABCD Fibonacci መጠኖች ከፓተርኑ ጋር ይዛመዳሉ።','መጠናት XABCD Fibonacci ምስቲ ቅርጺ ይሰማምዑ።'):t(...reasons[[0,1,2,3,4,5,5,6,6,7,7][types.indexOf(m.type)]]);
  const action=m.other?t('Watch for a close outside','ከክልሉ ውጭ መዝጋቱን ጠብቅ','ካብዚ ደረት ወጻኢ ክዕጾ ተጸበ')+' '+fmt(m.stop)+' – '+fmt(m.level):
    t((m.confirmed?'Closed ':'Needs a close ')+side+' '+fmt(m.level),
      'ከ'+fmt(m.level)+' '+side+(m.confirmed?' ተዘግቷል':' መዝጋት አለበት'),
      'ካብ '+fmt(m.level)+' '+side+(m.confirmed?' ተዓጽዩ':' ክዕጾ ኣለዎ'))+
      ' · × '+t('Invalid at','የሚሰረዝበት','ዝስረዘሉ')+' '+fmt(m.stop);
  summary.textContent=[source.id+' · '+source.tf+' · '+m.type+' · '+state,
    reason,action,'T? '+t('Possible target','ሊደርስበት የሚችለው ዋጋ','ክበጽሖ ዝኽእል ዋጋ')+' '+fmt(m.target)+(m.other?' / '+fmt(m.other):''),
    t('Research only. Targets are uncertain.','ለጥናት ብቻ። ግቡ ዋስትና የለውም።','ንመጽናዕቲ ጥራይ። እቲ ዕላማ ውሕስነት የብሉን።')].join('\n');
  primitive=overlay(m);
  source.series.attachPrimitive(primitive);
}
toggle.onclick=()=>{enabled=!enabled;refresh();};
options.onchange=picker.onchange=refresh;
byId('chartCleanButton').addEventListener('click',()=>{enabled=false;refresh();});
document.addEventListener('change',e=>{if(['uiLang','primeAiLanguage'].includes(e.target.id))refresh();});
window.PrimePatterns={bind(next){detach();source=next;refresh();}};
})();
