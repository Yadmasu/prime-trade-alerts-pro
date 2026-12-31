"""Holdout replay at five-minute resolution. Retry only while untouched.
Read event list from compare_v6.py and raw <timestamp><market>.five snapshots.
The four-hour exit deadline is fixed relative to the confirmation.
"""
import json
import argparse
from pathlib import Path
from collections import Counter
from math import isfinite
from compare_v6 import counts,trades,summary

def replay(sig, bars, window, delay):
    d = 1 if sig['side']=='LONG' else -1
    for i,b in enumerate(bars):
        if 5*i >= window:
            return 'expired'
        # A 30-minute retry cannot chase a second candle that closed outside drift.
        if i==3 and abs(bars[i-1]['c']-sig['entry'])>sig['max_drift']:
            return 'missed'
        entry = b['o']
        risk = d*(entry-sig['stop'])
        if (i*5 >= delay and abs(entry-sig['entry']) <= sig['max_drift']
                and entry > 0 and sig['stop'] > 0 and isfinite(risk) and risk > 0 and d*(sig['tp1']-entry)>0):
            break
        if b['l'] <= min(sig['stop'],sig['tp1']) or b['h'] >= max(sig['stop'],sig['tp1']):
            return 'missed'
    for bar in bars[i:]:
        if d*(bar['l' if d==1 else 'h']-sig['stop']) <= 0:
            price = d*min(d*bar['o'],d*sig['stop'])
            break
        if d*(bar['h' if d==1 else 'l']-sig['tp1']) >= 0:
            price = sig['tp1']
            break
        price = bar['c']
    net = d*(price-entry)-.001*(entry+price)
    return dict(net_r=net/risk,exit_ms=bar['t']+300000)

def load(symbol,t):
    raw=json.loads(Path(str(t)+symbol+'.five').read_text())
    if len(raw)!=48:
        raise ValueError("missing history")
    bars=[]
    for n,b in enumerate(raw):
        if b['s']!=symbol or b['i']!='5m' or b['t']!=t+n*300000 or b['T']!=b['t']+299999:
            raise ValueError('invalid frame')
        o,h,l,c=map(float,(b[k] for k in 'ohlc'))
        if not 0<l<=min(o,c)<=max(o,c)<=h or not isfinite(h):
            raise ValueError('invalid price')
        bars.append(dict(t=b['t'],o=o,h=h,l=l,c=c))
    return bars

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--expanded',action='store_true',help='Include unseen markets at the frozen 1.5x threshold')
    args=parser.parse_args()
    end=json.loads(Path('results.json').read_text())['end']
    events=json.loads(Path('events.json').read_text())
    if args.expanded:
        additional=json.loads(Path('additional.json').read_text())
        if {e[0] for e in events} & {e[0] for e in additional}:
            raise ValueError('overlapping samples')
        events.extend(additional)
    busy=Counter()
    for symbol,t,sig in sorted(events,key=lambda x:x[1]):
        if not end-12*86400000<=t<=end-14400000:
            continue
        bars=load(symbol,t)
        for delay in (0,5,15):
            for volume in ((1.5,) if args.expanded else (1.,1.2,1.5)):
                if sig['volume']<volume:
                    continue
                for window in (5,15,30):
                    key=f"delay{delay}/volume{volume}/window{window}"
                    c=counts[key]
                    c[sig['side']]+=1
                    if busy[key,symbol]>t:
                        c['overlap']+=1
                        continue
                    r=replay(sig,bars,window,delay)
                    if isinstance(r,str):
                        c[r]+=1
                    else:
                        busy[key,symbol]=r['exit_ms']
                        trades[key].append(r)
    print(json.dumps({k:summary(k) for k in counts},indent=2))

if __name__=='__main__':
    main()
