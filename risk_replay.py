"""Offline comparison. Pass candle folders and event files as sample=folder=events.
Example: python risk_replay.py funding archive=old=arc.jsonl new=fresh=holdout.jsonl
Sample names: archive (Nov 6-10), calendar (Nov 11), new and previous.
Funding folder contains fundingHistory JSON arrays, with one coin per file.
"""
import json
import math
import sys
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import chdir

import scanner
from audit_v6 import END, CUT, STEP, utc
from risk_events import frames, ARCHIVE_END, CALENDAR_END
from risk_management import HOUR, POLICIES, simulate
from target_replay import START


def funding(folder):
    all_rates = defaultdict(dict)
    for path in Path(folder).glob('*.json'):
        for r in json.loads(path.read_text()):
            t = int(r['time'])
            hour = t//HOUR*HOUR
            rate = float(r['fundingRate'])
            series = all_rates[r['coin']]
            if t-hour>=60000 or not math.isfinite(rate) or series.get(hour,rate)!=rate:
                raise ValueError(f'invalid funding at {t}')
            series[hour] = rate
    return all_rates


def sample(name,t):
    if name=='archive':
        return 'calendar',ARCHIVE_END
    if t<=CALENDAR_END:
        return 'calendar',CALENDAR_END
    if t<=START:
        return 'early_'+name,START
    return name,CUT if t<=CUT else END


def compare(symbol,events,frame,rates,name):
    m,h,f,ht,ft = frame
    rows = []
    busy = defaultdict(int)
    lock = 0
    missing = []
    for coin,t,s in sorted(events,key=lambda e:e[1]):
        assert coin==symbol and s['confirmed_at']==t
        label,limit = sample(name,t)
        if t+16*STEP>limit:
            continue
        i = (t-m[0]['t'])//STEP
        a,b = bisect_right(ht,t),bisect_right(ft,t)
        bars = m[i:i+16]
        hist = m[max(0,i-1248):i]
        hours = h[max(0,a-408):a]
        # Recheck all mandatory candle gates at the original decision time.
        with patch.object(scanner,'time',SimpleNamespace(time=lambda:t/1000)), \
                patch.object(scanner,'MIN_VOLUME_RATIO',1.5):
            check = scanner.confirmed_signal(hist,hours,f[max(0,b-270):b])
        if not check or any(check[k]!=s[k] for k in
                ('side','entry','stop','tp1','tp2','tp3','quality','volume','max_drift')):
            raise ValueError(f'event mismatch {coin} {t}')
        info = dict(sample=label,symbol=coin,t=t,utc=utc(t),side=s['side'],
                    quality=s['quality'],original_stop=s['stop'],
                    tp1=s['tp1'],tp2=s['tp2'],tp3=s['tp3'])
        gaps = [x['t'] for x in bars[1:] if x['t']%HOUR==0 and x['t'] not in rates]
        if gaps:
            missing.append(dict(**info,hours=gaps))
            continue
        results = {key:simulate(check,hist,hours,bars,rates,p) for key,p in POLICIES.items()}
        if results['baseline'] is None:
            assert not any(results.values())
            continue
        # No earlier exit can open another slot in the common cohort.
        common = t>=lock
        if common:
            lock=t+16*STEP
        for key,r in results.items():
            admitted = bool(r and t>=busy[key])
            if admitted:
                busy[key]=r['exit_ms']
            if not (common or admitted):
                continue
            if not r:
                rows.append(dict(**info,policy=key,common=True,admitted=False,accepted=False))
                continue
            # Same entry set and stops for stress; charge twice the cost ex post.
            stress = r['net_r']-r['fees_r']-r['slippage_r']
            rows.append(dict(**info,policy=key,common=common,admitted=admitted,
                             accepted=True,stress_r=stress,**r))
    return rows,missing


def run(funding_dir,specs):
    rates = funding(funding_dir)
    for spec in specs:
        name,folder,path = spec.split('=',2)
        if name not in ('archive','calendar','new','previous'):
            raise ValueError(name)
        for line in Path(path).read_text().splitlines():
            obj=json.loads(line)
            sym=obj['symbol']
            if 'error' in obj:
                yield obj
                continue
            if not obj['events']:
                continue
            with chdir(folder):
                frame=frames(sym,name=='archive')
            rows,gaps=compare(sym,obj['events'],frame,rates[sym],name)
            yield dict(symbol=sym,rows=rows,missing=gaps)


if __name__=='__main__':
    for record in run(sys.argv[1],sys.argv[2:]):
        print(json.dumps(record),flush=True)
