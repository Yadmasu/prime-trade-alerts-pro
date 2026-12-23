const test=require('node:test'), assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {candleCountdown}=require('../chart-extras.js');
const html=fs.readFileSync(require.resolve('../index.html'),'utf8');
const code=html.slice(html.indexOf('async function candles('),html.indexOf('function evaluate(candles15'));
const day=86400000;
test('UTC week rollover and leap month',()=>{
 assert.equal(candleCountdown('1w',Date.UTC(2026,11,27,23,59,59)).remainingMs,1000);
 assert.equal(candleCountdown('1M',Date.UTC(2024,1,1)).remainingMs,29*day);
});
test('exclude open monthly bars, malformed OHLC and unrelated markets',async()=>{
 const bar={s:'BTC',i:'1M',t:Date.UTC(2026,11,1),o:20,h:23,l:18,c:21,v:100};
 let now=bar.t+30*day;
 const ctx={Date:class extends Date{static now(){return now}},DAY:day,tfMs:{'1M':30*day},api:async()=>[bar,{...bar,s:'ETH',c:22},{...bar,h:19},{...bar,v:-1},{...bar,i:'1d',c:23},{...bar,T:now,c:20}]};
 vm.runInNewContext(code,ctx);
 const read=()=>ctx.candles('BTC','1M',60);
 assert.equal((await read()).length,0);
 now+=day;
 assert.equal((await read())[0].c,21);
 bar.t=Date.UTC(2024,1,1);now=Date.UTC(2024,2,1);
 assert.equal((await read()).length,1);
});
