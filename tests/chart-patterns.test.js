const assert=require('node:assert/strict');
const {detect,types}=require('../chart-patterns');
function bars(row,tail=[]){
  const path=[row[0]+Math.sign(row[1]-row[0])*3,...row,...(tail.length?tail:[row.at(-1)+Math.sign(row.at(-2)-row.at(-1))])];
  const out=[];
  for(let i=1;i<path.length;i++)for(let j=0;j<5;j++){
    const c=100+path[i-1]+(path[i]-path[i-1])*j/5;
    out.push({t:1700000000000+out.length*900000,o:c,c,h:c+.05,l:c-.05,v:120});
  }
  return out;
}
const cases=[
 [0,10,4,14],[0,10,4,21,15,26],[0,10,4,21,15,26,18,23,15],
 [0,10,4,10],[0,-10,-4,-10],[0,10,5,14,5,10],[0,-10,-5,-14,-5,-10],
 [0,10,2,8,4,6],[0,10,4,12,8,14],[0,10,7,9,6,8],[0,-10,-7,-9,-6,-8]
];
for(const [i,row] of cases.entries()){
 const data=bars(row),[m]=detect(data,[types[i]]);
 assert.ok(m,types[i]);assert.equal(m.confirmed,false);
 assert.equal(detect(data,[]).length,0);
 const close=m.level-100+m.dir*.5;
 const [confirmed]=detect(bars(row,[row.at(-1)+Math.sign(row.at(-2)-row.at(-1)),close,close]),[types[i]]);
 assert.ok(confirmed?.confirmed,types[i]+' breakout');
}
assert.deepEqual(detect(bars([1,1,1,1,1])),[]);
assert.deepEqual(detect(bars([0,1,2,3,4])),[]);
assert.deepEqual(detect(bars([0,10,3,7])),[]);
assert.deepEqual(detect(bars(cases[3],[3,12,12]),[types[3]]),[]);
assert.deepEqual(detect(bars(cases[3],[-4,-4]),[types[3]]),[]);
const bad=bars(cases[3]);bad[7].c=NaN;assert.deepEqual(detect(bad),[]);
if(process.argv.includes('--fixture'))console.log(JSON.stringify(bars(cases[3])));
