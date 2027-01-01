import json,time,subprocess,pathlib
end=1798761600000 # Jan 1 UTC
pathlib.Path('data').mkdir(exist_ok=True)
for coin in json.loads(pathlib.Path(__file__).with_name("metrics.json").read_text())["markets"]:
 p=pathlib.Path('data/'+coin+'.json')
 if p.exists():continue
 req=dict(type='candleSnapshot',req=dict(coin=coin,interval='15m',startTime=end-4900*900000,endTime=end-1))
 try:
  rows=json.loads(subprocess.check_output(['curl','--max-time','25','-fsS','https://api.hyperliquid.xyz/info','-H','Content-Type: application/json','-d',json.dumps(req)]))
  print(coin,len(rows),flush=True)
  if len(rows)==4900 and all(r['t']==end-(4900-i)*900000 and r['s']==coin and r['i']=='15m' for i,r in enumerate(rows)):p.write_text(json.dumps(rows))
 except Exception as e: print(e)
 time.sleep(1.3)
import json,time,pathlib,subprocess
for _ in range(2):
 for file in sorted(pathlib.Path('data').glob('*.json')):
  coin=file.stem
  p=file.with_suffix('.rates')
  if p.exists():continue
  try:
   start=1798761600000-34*86400000
   out={}
   while start<1798761600000:
    req=dict(type='fundingHistory',coin=coin,startTime=start,endTime=1798761600000-1)
    rows=json.loads(subprocess.check_output(['curl','--max-time','30','-fsS','https://api.hyperliquid.xyz/info','-H','Content-Type: application/json','-d',json.dumps(req)]))
    if not rows or rows[-1]['time']<start:break
    out.update({r['time']//3600000*3600000:float(r['fundingRate']) for r in rows if r['coin']==coin})
    start=rows[-1]['time']+1
    if len(rows)<500:break
    time.sleep(.7)
   print(coin,len(out),flush=True)
   if out:p.write_text(json.dumps(out))
  except Exception as e:print(e)
  time.sleep(1)

