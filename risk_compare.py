"""Summarize risk_replay JSON lines, including admission and matched attribution."""
import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from audit_v6 import metrics
from risk_management import POLICIES

SAMPLES = {
    'previous_38d': {'previous'},
    'previous_early': {'early_previous'},
    'new_49d': {'new','early_new'},
    'new_38d': {'new'},
    'new_early': {'early_new'},
    'calendar': {'calendar'},
}


def key(r):
    return r['symbol'],r['t']


def attribution(common,accepted):
    """Separate sample selection, changed exits and mechanical position sizing."""
    baseline={key(r):r['net_r'] for r in common}
    if len(baseline)!=len(common):
        raise ValueError('duplicate cohort')
    chosen=sum(baseline[key(r)] for r in accepted)
    fixed=sum(r['same_size_r'] for r in accepted)
    resized=sum(r['net_r'] for r in accepted)
    return dict(cohort=len(common),matched=len(accepted),base=sum(baseline.values()),
                selected_base=chosen,fixed_units=fixed,matched_r=resized,
                selection_delta=chosen-sum(baseline.values()),exit_delta=fixed-chosen,
                sizing_delta=resized-fixed)


def day_interval(common,accepted):
    """Paired difference at original size, re-sampling whole UTC entry days.
    Excluded trades stay in cash. Descriptive sensitivity, not a significance test.
    """
    deltas=defaultdict(float)
    for r in common:
        deltas[r['utc'][:10]]-=r['net_r']
    for r in accepted:
        deltas[r['utc'][:10]]+=r['same_size_r']
    values=list(deltas.values())
    if len(values)<5:
        return None,None
    rng=random.Random(5661)
    samples=sorted(sum(rng.choices(values,k=len(values))) for _ in range(3000))
    return samples[75],samples[2924]


def summary(rows):
    for label,samples in SAMPLES.items():
        for side in ('both','LONG','SHORT'):
            sub=[r for r in rows if r['sample'] in samples and side in ('both',r['side'])]
            base=[r for r in sub if r['common'] and r['policy']=='baseline']
            for policy in POLICIES:
                eligible=[r for r in sub if r['policy']==policy and r['accepted']]
                portfolio=[r for r in eligible if r['admitted']]
                paired=[r for r in eligible if r['common']]
                lo,hi=day_interval(base,paired)
                yield dict(sample=label,side=side,policy=policy,**metrics(portfolio),
                           funding_r=sum(r['funding_r'] for r in portfolio),
                           stress_r=sum(r['stress_r'] for r in portfolio),
                           median_stop_pct=statistics.median(r['risk_pct'] for r in portfolio) if portfolio else None,
                           **attribution(base,paired),day_delta_low=lo,day_delta_high=hi)


def write(path,rows):
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        for row in rows:
            w.writerow({k:json.dumps(v) if isinstance(v,list) else v for k,v in row.items()})


if __name__=='__main__':
    events=list(map(json.loads,Path(sys.argv[1]).read_text().splitlines()))
    if any(x.get('missing') for x in events):
        raise ValueError('missing funding in comparison')
    rows=[r for x in events for r in x.get('rows',[])]
    out=Path(sys.argv[2])
    write(out/'PRIME_risk_results.csv',list(summary(rows)))
    write(out/'PRIME_risk_trades.csv',rows)
    if len(sys.argv)>3:
        write(out/'PRIME_minute_check.csv',list(map(json.loads,Path(sys.argv[3]).read_text().splitlines())))
