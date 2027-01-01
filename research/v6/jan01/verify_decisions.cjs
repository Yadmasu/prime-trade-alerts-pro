// Pipe JSON lines containing [15m,1h,4h,signal at 1x or null].
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('index.html','utf8'),ctx={};
for(const name of ['ema','atr','volumeRatio','openingRangeAndVwap','structureTargets','confirmEntry']){
 const start=src.indexOf('function '+name+'(');
 vm.runInNewContext(src.slice(start,src.indexOf('\n}',start)+2),ctx);
}
let n=0,hits=0;
const input=require('node:readline').createInterface({input:process.stdin});
input.on('line',line=>{
 const [m,h,f,s]=JSON.parse(line);
 for(const ratio of [1,1.2,1.5]){
   ctx.scannerVolume=ratio;
   const r=ctx.confirmEntry(m,{},h,f,m.at(-1).t+900000);
   assert.equal(r.confirmed,!!s&&s.volume>=ratio,JSON.stringify([m.at(-1).t,r.reason,s]));
   assert.equal(Object.values(r.points).reduce((a,b)=>a+b),r.quality);
   if(r.confirmed){
     hits++;
     assert.equal(r.side,s.side);
     for(const k of ['quality','entry','stop','tp1','tp2','tp3'])assert.ok(Math.abs(r[k]-s[k])<1e-10*Math.abs(s[k]));
     assert.deepEqual({...r.points},s.quality_points);
   }
   n++;
 }
});
input.on('close',()=>{assert.ok(n&&hits);console.log({n,hits});});
