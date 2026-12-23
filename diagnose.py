"""Break down the strict held-retest and stop gates without changing eligibility."""
from collections import Counter
from bisect import bisect_right
import scanner as s
from entry_rules import structure_ok,retest_level
from replay_market import replay_inputs
from unittest.mock import patch
import json,sys

def audit(symbol,end,days):
    m,h,f,ht,ft,start=replay_inputs(symbol,end,days)
    detail=Counter()
    for i in range(start,len(m)):
        if not s.volume_ratio(m[i-20:i+1])>=s.MIN_VOLUME_RATIO:continue
        ts=m[i]['t']+900000
        hi,fi=bisect_right(ht,ts),bisect_right(ft,ts)
        rows=m[i-1247:i+1]
        hours=h[hi-408:hi]
        diag=Counter()
        with patch.object(s.time,'time',lambda:ts/1000):
            signal=s.confirmed_signal(rows,hours,f[fi-270:fi],diag)
        if signal:
            detail['eligible_before_execution']+=1
            continue
        side='LONG' if s.breaks_structure(rows,'LONG') else 'SHORT'
        if diag['no_held_retest']:
            d=1 if side=='LONG' else -1
            k='h' if d==1 else 'l'
            for j in (-3,-4,-5):
                edge=max(d*r[k] for r in rows[j-6:j])
                if d*rows[j]['c']<=edge:continue
                if any(d*r['c']<=edge for r in rows[j+1:-1]):detail['lost_level']+=1
                elif retest_level(rows,side) is None:detail['no_touch']+=1
                else:detail['no_simultaneous_ema21_hold']+=1
                break
            else:detail['no_prior_breakout']+=1
        elif diag['hourly_structure'] or diag['stop_outside_limit']:
            detail['risk_over_limit' if structure_ok(hours,side) else 'hourly_structure']+=1
        elif diag['opposing_daily_extreme']:detail['opposing_extreme']+=1
    return detail
if __name__=='__main__':print(json.dumps(audit(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))))
