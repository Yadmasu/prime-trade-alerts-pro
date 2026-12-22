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
 const bars=(n,step)=>Array.from({length:n},(_,i)=>({t:(i-n)*step,o:100,c:100,h:105,l:97}));
 const result=lab.replay(bars(111,900000),bars(200,3600000),bars(200,14400000),(a,x,h,f,t)=>{
 assert.ok(h.at(-1).t+3600000<=t&&f.at(-1).t+14400000<=t);
 return {confirmed:true,entry:100,a:1,side:'LONG',stop:98,tp1:104};},20);
 assert.deepEqual(result,{tested:1,trades:1,wins:0,net:-1.1});
});
