const fs=require('node:fs'),vm=require('node:vm'),test=require('node:test'),assert=require('node:assert/strict');
const src=fs.readFileSync(require('node:path').join(__dirname,'..','index.html'),'utf8');
const ctx={};
for(const name of ['ema','atr','volumeRatio','openingRangeAndVwap','structureTargets','confirmEntry']){
  const start=src.indexOf('function '+name+'(');
  vm.runInNewContext(src.slice(start,src.indexOf('\n}',start)+2),ctx);
}
const close=Date.parse('2026-12-30T07:45:00-05:00');
function series(step){
  return Array.from({length:120},(_,i)=>{
    const c=100+i/10;
    return {t:(Math.floor(close/step)-120+i)*step,o:c-.1,c,h:c+.2,l:c-.2,v:12};
  });
}
test('07:45 ET close is current at 07:56, even after a five-minute entry expires',()=>{
  const check=(clock,window)=>ctx.confirmEntry(series(900000),{},series(3600000),series(14400000),clock,window);
  const now=Date.parse('2026-12-30T07:56:00-05:00');
  for(const minutes of [5,15,30]){
    const s=check(now,minutes*60000);
    assert.equal(s.checks.fresh,true);
    assert.equal(s.reason.includes('entry expired'),minutes===5);
    assert.equal(s.confirmed,false);
    assert.ok(Number.isFinite(s.quality));
    for(const key of ['entry','stop'])assert.ok(s.preview[key]>0);
    assert.equal(s.checks.targets,false);
    assert.equal(s.preview.tp3,undefined);
  }
  for(const clock of [close-1,close+900000]){
    const s=check(clock,1800000);
    assert.equal(s.checks.fresh,false);
    assert.equal(s.preview,null);
  }
});

test('Confirmed Signals clears the last selected market and ignores empty feeds',async()=>{
  const nodes={};
  const $=id=>nodes[id]??={value:'',textContent:'',classList:{toggle(){},add(){this.hidden=true;}},
    replaceChildren(){this.textContent='';}};
  $('cryptoDetail').textContent='VVV';
  const data={dry:false,now:close+5000,at_ms:close+4000,signals:[],confirmed:0,
    incomplete_sources:[],deferred:0,excluded:{},unavailable:{},discovered:1,eligible:1,evaluated:1};
  const context={$,marketRows:[],moverFilter:'confirmed',compact:String,document:{hidden:true,addEventListener(){}},
    performance,AbortSignal,clearTimeout,fetch:async()=>({ok:true,json:async()=>data})};
  const start=src.indexOf('let feedRefresh,feedRevision');
  vm.runInNewContext(src.slice(start,src.indexOf('function showCryptoDetail',start)),context);
  context.renderCryptoMarket();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal($('cryptoDetail').textContent,'');
  assert.ok($('cryptoDetail').classList.hidden);
  assert.equal($('cryptoMarketList').textContent,'No active confirmed signals.');
  assert.match($('marketListStatus').textContent,/0 confirmed/);
});

test('current EMA direction is informational while breakout alignment is pending',()=>{
  const panel={};
  ctx.$=()=>panel;
  ctx.esc=s=>s;
  const start=src.indexOf('function renderSignalQuality(');
  vm.runInNewContext(src.slice(start,src.indexOf('\n}',start)+2),ctx);
  const bars=series(900000);
  const check=()=>ctx.confirmEntry(bars,{},series(3600000),series(14400000),close);
  const result=check();
  assert.equal(result.emaSide,'LONG');
  assert.equal(result.checks.breakout,false);
  assert.equal(result.confirmed,false);
  ctx.renderSignalQuality(result);
  assert.match(panel.innerHTML,/BULLISH/);
  assert.match(panel.innerHTML,/since breakout<\/span><b>PENDING/);
  for(const r of bars) Object.assign(r,{o:220-r.o,c:220-r.c,h:220-r.l,l:220-r.h});
  const short=check();
  assert.equal(short.emaSide,'SHORT');
  ctx.renderSignalQuality(short);
  assert.match(panel.innerHTML,/BEARISH/);
  bars.at(-3).c-=1;
  bars.at(-3).l-=1;
  const conflict=check();
  assert.equal(conflict.checks.breakout,true);
  assert.equal(conflict.checks.cross,false);
  ctx.renderSignalQuality(conflict);
  assert.match(panel.innerHTML,/since breakout<\/span><b>WAIT/);
});

test('SUI regression separates setup weights, cost gate and trend diagnostics',()=>{
  const frames=JSON.parse(fs.readFileSync('sui_20261231.json','utf8'))
    .map(frame=>frame.map(([t,o,h,l,c,v])=>({t,o,h,l,c,v})));
  const [m,h,f]=frames;
  const result=ctx.confirmEntry(m,{},h,f,m.at(-1).t+900000);
  assert.equal(result.confirmed,false);
  assert.equal(result.checks.costs,false);
  assert.equal(result.checks.structure1h,false);
  assert.equal(result.quality,Object.values(result.points).reduce((a,b)=>a+b));
  assert.equal(Object.values(result.weights).reduce((a,b)=>a+b),10);
  assert.equal(result.weights.vwap,2);
  for(const gate of ['costs','fresh','risk','targets','clearance','session','validWindow']){
    assert.equal(result.weights[gate],undefined);
  }
  assert.equal(result.preview.tp1,.57333);
  assert.equal(result.preview.tp2,.57619);
  assert.equal(result.preview.tp3,.57745);
});
