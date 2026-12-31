const test = require('node:test');
const assert = require('node:assert/strict');
const source = require('node:fs').readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
test('preview and confirmed level cards warn only beyond 3% on either side',()=>{
  const ctx = {fmt:String};
  for(const name of ['stopWarning','levelGrid']){
    const i = source.indexOf('function '+name+'(');
    require('node:vm').runInNewContext(source.slice(i,source.indexOf('\n}',i)+2),ctx);
  }
  for(const stop of [95,96.999,97,99,101,103,103.001,105]){
    const html = ctx.levelGrid({entry:100,stop});
    assert.equal(html.includes('Risk warning'),Math.abs(stop-100)>3);
    assert.ok(html.includes('TP3'));
  }
  assert.ok(!ctx.levelGrid().includes('Risk warning'));
});

test('structure cards report actual reward per risk and cost estimate',()=>{
  const ctx={fmt:String};
  for(const name of ['stopWarning','levelGrid']){
    const i=source.indexOf('function '+name+'(');
    require('node:vm').runInNewContext(source.slice(i,source.indexOf('\n}',i)+2),ctx);
  }
  const html=ctx.levelGrid({entry:100,stop:95,tp1:101,tp2:103,tp3:104,
    zones:[{sources:['1H'],repeated:true}]});
  assert.match(html,/TP1 · 0.20R gross<br>0.15R est. net/);
  assert.match(html,/1H · repeated level/);
  assert.match(html,/TP3 · 0.80R gross/);
  assert.match(html,/Risk warning/);
});
