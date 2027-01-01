'use strict';
const PrimeLab=(()=>{
  function risk(balance,percent,entry,stop,costBps,multiplier=1,whole=false){
    if(![balance,percent,entry,stop,multiplier].every(x=>Number.isFinite(x)&&x>0)||
       !Number.isFinite(costBps)||costBps<0||percent>100||entry===stop)throw Error('Check balance, risk, entry, stop and costs.');
    const budget=balance*percent/100, distance=Math.abs(entry-stop),d=Math.sign(entry-stop);
    const cost=multiplier*(distance+entry*costBps/10000);
    const units=whole?Math.floor(budget/cost):Math.floor(budget/cost*1e8)/1e8;
    const targets=[]; // Manual sizing has no market history.
    if(!units||!Number.isFinite(units))throw Error('No valid size within budget.');
    return {units,loss:units*cost,targets,side:d>0?'LONG':'SHORT'};
  }
  function note(lang,s){
    const words={en:['Close','Rising','Falling','Flat','No confirmed entry'],am:['የመዝጊያ ዋጋ','ወደ ላይ','ወደ ታች','ለውጥ የለም','የተረጋገጠ መግቢያ የለም'],ti:['ዋጋ መዕጸዊ','ይውስኽ ኣሎ','ይንኪ ኣሎ','ለውጢ የለን','ዝተረጋገጸ መእተዊ የለን']}[lang];
    const bars=s.candles, last=bars.at(-1).c, prev=bars.at(-2).c, alert=s.confirmed;
    const usable=alert?.confirmed===true && Date.now()>=alert.time && Date.now()-alert.time<900000;
    return [s.id,s.timeframe,words[0]+' '+last,words[last>prev?1:last<prev?2:3],usable?alert.side:words[4]].join(' · ');
  }
  function held(rows,slow,long){
    const d=long?1:-1, high=long?'h':'l',low=long?'l':'h';
    if(rows.length<16)return false;
    for(let j=rows.length-3;j>=rows.length-10;j--){
      const edge=Math.max(...rows.slice(j-6,j).map(b=>d*b[high]));
      if(d*rows[j].c<=edge)continue;
      const rest=rows.slice(j+1,-1);
      const touch=rest.findIndex(b=>d*b[low]<=edge);
      return rows.slice(j+1).every(b=>d*b.c>edge)&&touch>=0&&rest.length-touch<=3;
    }
    return false;
  }
  function replay(rows,hours,four,confirm,bps){
    if(!Number.isFinite(bps)||bps<0)throw Error('Check costs.');
    for(const [bars,step] of [[rows,900000],[hours,3600000],[four,14400000]]){
      if(bars.some((r,i)=>!Number.isFinite(r.t)||i&&r.t-bars[i-1].t!==step))throw Error('Missing or duplicate bars.');
    }
    let tested=0, trades=0, wins=0,net=0,peak=0,drawdown=0,fees=0,losses=0;
    for(let i=109;i<rows.length-1;i++){
      const now=rows[i].t+900000,h=hours.filter(b=>b.t+3600000<=now),f=four.filter(b=>b.t+14400000<=now);
      if(h.length<95||f.length<95)continue;
      tested++;
      const s=confirm(rows.slice(0,i+1),{},h,f,now);
      if(!s.confirmed)continue;
      const d=s.side==='LONG'?1:-1,entry=rows[i+1].o,r=d*(entry-s.stop);
      if(!(entry>0&&s.stop>0&&r>0&&d*(s.tp1-entry)>(s.tp1+entry)*bps/20000)||Math.abs(entry-s.entry)>Math.min(s.entry*.005,s.a*.35))continue;
      let exit, j=i+1;
      for(;j<=Math.min(i+16,rows.length-1);j++){
        const b=rows[j];
        if(d>0?b.l<=s.stop:b.h>=s.stop){exit=d*Math.min(d*s.stop,d*b.o);break;}
        if(d>0?b.h>=s.tp1:b.l<=s.tp1){exit=s.tp1;break;}
        if(j===i+16)exit=b.c;
      }
      if(exit===undefined)break;
      const result=(d*(exit-entry)-(entry+exit)*bps/20000)/r;
      trades++; wins+=Number(result>0); net+=result; losses+=Number(result<0); fees+=(entry+exit)*bps/20000/r; peak=Math.max(peak,net); drawdown=Math.max(drawdown,peak-net); i=Math.min(i+16,j);
    }
    return {tested,trades,wins,net,losses,fees,drawdown};
  }
  const contracts=Object.freeze({ES:50,MES:5,NQ:20,MNQ:2,GC:100,MGC:10,CL:1000,MCL:100,YM:5,MYM:.5,RTY:50,M2K:5});
  return {risk,note,replay,held,contracts};
})();
if(typeof module!=='undefined')module.exports=PrimeLab;
