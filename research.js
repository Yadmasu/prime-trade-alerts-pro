'use strict';
const PrimeLab=(()=>{
  function risk(balance,percent,entry,stop,costBps,multiplier=1,whole=false){
    if(![balance,percent,entry,stop,multiplier].every(x=>Number.isFinite(x)&&x>0)||
       !Number.isFinite(costBps)||costBps<0||percent>100||entry===stop)throw Error('Check balance, risk, entry, stop and costs.');
    const budget=balance*percent/100, distance=Math.abs(entry-stop),d=Math.sign(entry-stop);
    const cost=multiplier*(distance+entry*costBps/10000);
    const units=whole?Math.floor(budget/cost):Math.floor(budget/cost*1e8)/1e8;
    const targets=[2,3,4].map(n=>entry+d*n*distance);
    if(!units||targets.some(x=>x<=0)||!Number.isFinite(units))throw Error('No valid size or targets within budget.');
    return {units,loss:units*cost,targets,side:d>0?'LONG':'SHORT'};
  }
  function note(lang,s){
    const words={en:['Close','Rising','Falling','Flat','No confirmed entry'],am:['የመዝጊያ ዋጋ','ወደ ላይ','ወደ ታች','ለውጥ የለም','የተረጋገጠ መግቢያ የለም'],ti:['ዋጋ መዕጸዊ','ይውስኽ ኣሎ','ይንኪ ኣሎ','ለውጢ የለን','ዝተረጋገጸ መእተዊ የለን']}[lang];
    const bars=s.candles, last=bars.at(-1).c, prev=bars.at(-2).c, alert=s.confirmed;
    const usable=alert?.confirmed===true && Date.now()>=alert.time && Date.now()-alert.time<=60000;
    return [s.id,s.timeframe,words[0]+' '+last,words[last>prev?1:last<prev?2:3],usable?alert.side:words[4]].join(' · ');
  }
  function held(rows,slow,long){
    const d=long?1:-1, high=long?'h':'l',low=long?'l':'h';
    for(let j=rows.length-3;j>=rows.length-5;j--){
      const edge=Math.max(...rows.slice(j-6,j).map(b=>d*b[high]));
      if(d*rows[j].c<=edge)continue;
      const rest=rows.slice(j+1,-1);
      return rest.every(b=>d*b.c>edge)&&rest.some((b,i)=>d*b[low]<=edge&&d*b[low]<=d*slow[j+i+1]&&d*slow[j+i+1]<d*b.c);
    }
    return false;
  }
  function replay(rows,hours,four,confirm,bps){
    if(!Number.isFinite(bps)||bps<0)throw Error('Check costs.');
    for(const [bars,step] of [[rows,900000],[hours,3600000],[four,14400000]]){
      if(bars.some((r,i)=>!Number.isInteger(r.t)||r.t%step!==0||
        ![r.o,r.h,r.l,r.c,r.v].every(Number.isFinite)||r.v<0||r.l<=0||
        r.l>Math.min(r.o,r.c)||r.h<Math.max(r.o,r.c)||i&&r.t-bars[i-1].t!==step))throw Error('Missing or duplicate bars.');
    }
    const rejected={};
    const reject=key=>{rejected[key]=(rejected[key]||0)+1;};
    let tested=0, trades=0, wins=0,net=0,peak=0,drawdown=0,fees=0,losses=0;
    for(let i=109;i<rows.length;i++){
      const now=rows[i].t+900000,h=hours.filter(b=>b.t+3600000<=now),f=four.filter(b=>b.t+14400000<=now);
      if(h.length<95||f.length<95)continue;
      tested++;
      const s=confirm(rows.slice(0,i+1),{},h,f,now);
      if(!s.confirmed){
        const failed=Object.entries(s.checks||{}).find(([,value])=>value!==true);
        reject(failed?.[0]||'history');
        continue;
      }
      if(i+16>=rows.length){reject('incomplete');continue;}
      const d=s.side==='LONG'?1:-1,entry=rows[i+1].o,r=d*(entry-s.stop);
      if(r/entry<.015-1e-10||r/entry>.03+1e-10||Math.abs(entry-s.entry)>Math.min(s.entry*.005,s.a*.35)){
        reject('fill');continue;
      }
      let exit, j=i+1;
      for(;j<=Math.min(i+16,rows.length-1);j++){
        const b=rows[j];
        if(d>0?b.l<=s.stop:b.h>=s.stop){exit=d*Math.min(d*s.stop,d*b.o);break;}
        if(d>0?b.h>=s.tp1:b.l<=s.tp1){exit=s.tp1;break;}
        if(j===i+16)exit=b.c;
      }
      if(exit===undefined)break;
      const cost=(entry+exit)*bps/20000;
      const result=(d*(exit-entry)-cost)/r;
      trades++; wins+=Number(result>0); net+=result; losses+=Number(result<0); fees+=cost/r; peak=Math.max(peak,net); drawdown=Math.max(drawdown,peak-net); i=Math.min(i+16,j);
    }
    return {tested,trades,wins,net,losses,fees,drawdown,rejected};
  }
  const contracts=Object.freeze({ES:50,MES:5,NQ:20,MNQ:2,GC:100,MGC:10,CL:1000,MCL:100,YM:5,MYM:.5,RTY:50,M2K:5});
  return {risk,note,replay,held,contracts};
})();
if(typeof module!=='undefined')module.exports=PrimeLab;
