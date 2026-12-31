"""Offline event extraction for frozen V6 policies. No provider or order calls."""
import json
import sys
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from types import SimpleNamespace
from unittest.mock import patch

import scanner
from audit_v6 import END, STEP
from replay_market import replay_inputs, load

DAY = 96*STEP
CALENDAR_END = END-49*DAY  # Nov 12 00:00 UTC
CALENDAR_START = CALENDAR_END-80*STEP  # Nov 11 04:00, >=112 closed bars


ARCHIVE_START = CALENDAR_END-6*DAY  # Nov 6
ARCHIVE_END = CALENDAR_END-DAY


def frames(symbol,archive):
    if not archive:
        return replay_inputs(symbol,END,38)[:5]
    m,h,f = [load(symbol,k,step,ARCHIVE_END) for k,step in
             [('15m',STEP),('1h',4*STEP),('4h',16*STEP)]]
    return m,h,f,[r['t']+4*STEP for r in h],[r['t']+16*STEP for r in f]


def extract(symbol, calendar_only=False,archive=False):
    try:
        m,h,f,ht,ft = frames(symbol,archive)
    except (ValueError,FileNotFoundError) as err:
        return dict(symbol=symbol,error=str(err))
    events = []
    first = bisect_right([b['t'] for b in m],(ARCHIVE_START if archive else CALENDAR_START)-STEP)
    if first<110:
        return dict(symbol=symbol,error='short warmup')
    with patch.object(scanner,'MIN_VOLUME_RATIO',1.5), patch.object(
            scanner,'time',SimpleNamespace(time=lambda:t/1000)):
        for i in range(first,len(m)):
            t = m[i]['t']+STEP
            if calendar_only and t>CALENDAR_END:
                break
            if scanner.volume_ratio(m[i-20:i+1])<1.5:
                continue
            rows = m[max(0,i-1247):i+1]
            if not any(scanner.sequence(rows,s)[1] for s in ('LONG','SHORT')):
                continue
            a,b = bisect_right(ht,t),bisect_right(ft,t)
            sig = scanner.confirmed_signal(rows,h[max(0,a-408):a],f[max(0,b-270):b])
            if sig:
                assert scanner.valid_levels(sig)
                events.append((symbol,t,sig))
    return dict(symbol=symbol,events=events)


if __name__=='__main__':
    archive = '--archive' in sys.argv
    only = '--calendar' in sys.argv or archive
    with ProcessPoolExecutor(4) as pool:
        for x in pool.map(partial(extract,calendar_only=only,archive=archive),sys.argv[2 if only else 1:]):
            print(json.dumps(x),flush=True)
