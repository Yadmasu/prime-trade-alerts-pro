const test=require('node:test'),assert=require('node:assert/strict'),lab=require('../research.js');
test('risk including costs, contract rounding and invalid inputs',()=>{
 const r=lab.risk(1000,1,100,98,20);
 assert.ok(r.loss<=10&&r.loss>9.99);assert.deepEqual(r.targets,[104,106,108]);
 assert.deepEqual(lab.risk(1000,1,100,102,0,5,true).targets,[96,94,92]);
 assert.throws(()=>lab.risk(1000,1,100,100,20));
 assert.throws(()=>lab.risk(1000,1,100,97,0,50,true));
});
test('three languages and stale signals',()=>{
 for(const [l,label] of [['en','No confirmed entry'],['am','የተረጋገጠ'],['ti','ዝተረጋገጸ']])
 assert.ok(lab.note(l,{candles:[{c:1},{c:2}],confirmed:{confirmed:true,time:0}}).includes(label));
});
test('no lookahead, costs and stop first on simultaneous hits',()=>{
 const bars=(n,step)=>Array.from({length:n},(_,i)=>({t:(i-n)*step,o:100,c:100,h:105,l:97,v:100}));
 const result=lab.replay(bars(126,900000),bars(200,3600000),bars(200,14400000),(a,x,h,f,t)=>{
 assert.ok(h.at(-1).t+3600000<=t&&f.at(-1).t+14400000<=t);
 return {confirmed:true,entry:100,a:1,side:'LONG',stop:98,tp1:104};},20);
 assert.deepEqual(result,{tested:16,trades:1,wins:0,net:-1.099,losses:1,fees:.099,drawdown:1.099,rejected:{incomplete:15}});
});
test('retest requires the EMA and breakout level to hold on a separate bar',()=>{
 for(const d of [1,-1]){
  const rows=Array.from({length:12},()=>({h:101,l:99,c:100}));
  rows[9].c=100+d*3;
  const slow=rows.map(()=>100);
  assert.equal(lab.held(rows,slow,d===1),false);
  rows[10].c=100+d*2;
  assert.equal(lab.held(rows,slow,d===1),true);
  rows[10][d===1?'l':'h']=100+d*.5;
  assert.equal(lab.held(rows,slow,d===1),false);
 }
});
test('futures sizing uses dollars per point and integer units',()=>{
 for(const [key,value] of Object.entries({ES:50,MES:5,NQ:20,MNQ:2,GC:100,MGC:10,CL:1000,MCL:100,YM:5,MYM:.5,RTY:50,M2K:5})){
  assert.equal(lab.risk(100000,1,100,99,0,lab.contracts[key],true).units,1000/value);
 }
});
test('roundoff near minimum risk, no partial exit windows and invalid bars',()=>{
 const bars=(n,step)=>Array.from({length:n},(_,i)=>({t:(i-n)*step,o:10,c:10,h:10.5,l:9.9,v:100}));
 const simulate=n=>lab.replay(bars(n,900000),bars(200,3600000),bars(200,14400000),
  ()=>({confirmed:true,entry:10,a:1,side:'LONG',stop:9.850000000000001,tp1:10.3}),0);
 assert.equal(simulate(125).trades,0);
 assert.equal(simulate(126).wins,1);
 assert.throws(()=>lab.replay([{t:0,o:10,c:10,h:9,l:8,v:1}],[],[],()=>{},0));
});
