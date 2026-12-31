const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(require("path").join(__dirname,"..","index.html"),'utf8'),ctx={};
for(const name of ['ema','atr','volumeRatio','openingRangeAndVwap','structureTargets','confirmEntry']){
 const i=source.indexOf('function '+name+'(');
 vm.runInNewContext(source.slice(i,source.indexOf('\n}',i)+2),ctx);
}
const cache={}, events=JSON.parse(fs.readFileSync('./events.json'));
for(const [s,t,e] of events){
 const [m,h,f]=['15m','1h','4h'].map((interval,i)=>{
 const key=s+interval;
 cache[key]??=JSON.parse(fs.readFileSync('./'+key+'.json')).map(b=>Object.fromEntries(['t','o','h','l','c','v'].map(k=>[k,+b[k]])));
 return cache[key].filter(b=>b.t+[900000,3600000,14400000][i]<=t).slice(-[1248,408,270][i]);
 });
 const r=ctx.confirmEntry(m,{},h,f,t);
 assert.equal(r.confirmed,e.volume>=1.5);
 if(r.confirmed){assert.equal(r.side,e.side);assert.equal(r.quality,e.quality);assert.ok(Math.abs(e.stop-r.stop)<1e-8);for(const k of ['tp1','tp2','tp3'])assert.equal(r[k],e[k])}
 else assert.ok(r.preview&&r.quality>=0);
}
console.log(events.length,'matched');
