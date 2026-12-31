const assert=require('node:assert/strict'),fs=require('fs'),vm=require('vm');
const ctx={},html=fs.readFileSync('index.html','utf8');
for(const block of html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g))new vm.Script(block[1]);
for(const name of ['ema','atr','volumeRatio','openingRangeAndVwap','structureTargets','confirmEntry','stopWarning']){
 const i=html.indexOf('function '+name+'(');
 vm.runInNewContext(html.slice(i,html.indexOf('\n}',i)+2),ctx);
}
const [m,h,f]=JSON.parse(fs.readFileSync('sui_20261231.json')).map(a=>a.map(([t,o,h,l,c,v])=>({t,o,h,l,c,v})));
const s=ctx.confirmEntry(m,{},h,f,1798721100000);
console.log(s.reason,s.preview);
assert.equal(s.confirmed,false);
assert.equal(s.quality,7);
for(const flag of ['trend','cross','retest','costs'])assert.equal(s.checks[flag],false,flag);
for(const flag of ['breakout','clearance','volume','vwap','opening','fresh','candle','risk'])assert.equal(s.checks[flag],true,flag);
assert.deepEqual([s.preview.entry,s.preview.tp1,s.preview.tp2,s.preview.tp3],[.57318,.57333,.57619,.57745]);
assert.ok(Math.abs(s.preview.stop-.5585149285714286)<1e-10);
assert.ok(ctx.stopWarning({entry:100,stop:96}));
assert.ok(!html.includes('Risk 1.5%–3%')&&!html.includes('TP1 · 2R'));
