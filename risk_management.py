"""Pure offline management of confirmed V6 setups. No order or alert interface."""
from dataclasses import dataclass, replace
from math import isfinite

from entry_rules import valid_levels, covers_costs, structure_ok, sequence
from scanner import atr

STEP = 900_000
HOUR = 4*STEP


@dataclass(frozen=True)
class Policy:
    precision: bool = False
    local_stop: bool = False
    partial: bool = False
    breakeven: bool = False
    trail: bool = False
    min_net_rr: float = 0


MANAGED = Policy(local_stop=True, partial=True, breakeven=True, trail=True)
PRIMARY = replace(MANAGED, precision=True)
POLICIES = {
    'baseline': Policy(),
    'precision': Policy(precision=True),
    'local': Policy(local_stop=True),
    'thirds': Policy(partial=True),
    'breakeven': Policy(partial=True,breakeven=True),
    'trail': Policy(partial=True,trail=True),
    'managed': MANAGED,
    'primary': PRIMARY,
    'net_05': replace(MANAGED,min_net_rr=.5),
    'net_10': replace(MANAGED,min_net_rr=1),
    'primary_05': replace(PRIMARY,min_net_rr=.5),
    'primary_10': replace(PRIMARY,min_net_rr=1),
}


def precise(rows,side):
    """Require a held first touch, strong rejection and close through its range."""
    _,held = sequence(rows,side)
    touch,last = rows[-2:]
    d = 1 if side=='LONG' else -1
    edge = 'h' if d==1 else 'l'
    return (held and d*(touch['c']-(touch['h']+touch['l'])/2)>0
            and d*(last['c']-touch[edge])>0)


def protected_stop(rows,hours,side,entry):
    """Invalidate behind the latest hourly range and the entire retest.
    Retain 0.1 H1 ATR buffer and 1.5 H1 ATR floor even on a narrow retest.
    """
    if not structure_ok(hours,side):
        return None
    d = 1 if side=='LONG' else -1
    key = 'l' if d==1 else 'h'
    a = atr(hours)
    if not isfinite(a) or a<=0:
        return None
    edge = min(d*r[key] for r in hours[-3:]+rows[-2:])
    stop = d*min(edge-.1*a,d*entry-1.5*a)
    return stop if stop>0 else None


def planned_rr(d,entry,stop,targets,cost):
    # Best case for the intended scale-out, not an expectation of profit.
    risk = d*(entry-stop)+cost*(entry+stop)
    if d*(entry-stop)<=0:
        raise ValueError('invalid risk')
    reward = sum(d*(p-entry)-cost*(entry+p) for p in targets)/len(targets)
    return reward/risk


def break_even(entry,d,cost,carry=0):
    """Per remaining unit. carry is signed funding paid per unit so far."""
    return (entry*(1+d*cost)+d*carry)/(1-d*cost)


def trailing_level(closed,d):
    """No pivot is usable until two right-hand bars have closed."""
    if len(closed)<15:
        return None
    key = 'l' if d==1 else 'h'
    v = [d*r[key] for r in closed[-5:]]
    if v[2]<min(v[:2]) and v[2]<=min(v[3:]):
        return d*(v[2]-.1*atr(closed))
    return None


def simulate(s,rows,hours,bars,rates,policy,fee_bp=5,slip_bp=5):
    """Replay a frozen confirmed signal on 16 quarter-hours or 240 minutes.
    Portfolio admission and symbol overlap are handled by the caller.
    """
    if not valid_levels(s) or s.get('status')!='Active' or s.get('volume',0)<1.5:
        return None
    t = s['confirmed_at']
    interval = STEP if len(bars)==16 else 60000
    if (len(bars) not in (16,240) or any(b['t']!=t+i*interval for i,b in enumerate(bars))
            or rows[-1]['t']+STEP!=t or hours[-1]['t']+HOUR!=t//HOUR*HOUR
            or s['candle']+STEP!=t or t>=s['expires_at']):
        raise ValueError('misaligned or expired event')
    if not all(isfinite(x) and 0<=x<5000 for x in (fee_bp,slip_bp)):
        raise ValueError('invalid costs')
    side = s['side']
    d = 1 if side=='LONG' else -1
    if policy.precision and not precise(rows,side):
        return None
    entry = bars[0]['o']
    stop = protected_stop(rows,hours,side,s['entry']) if policy.local_stop else s['stop']
    if (not stop or not 0<entry<float('inf') or d*(entry-stop)<=0
            or abs(entry-s['entry'])>s['max_drift'] or not covers_costs(entry,s['tp1'],side)):
        return None
    targets = [s['tp1'],s['tp2'],s['tp3']] if policy.partial else [s['tp1']]
    cost = (fee_bp+slip_bp)/10000
    ratios = [planned_rr(d,p,stop,targets,cost) for p in (s['entry'],entry)]
    if min(ratios)<policy.min_net_rr:
        return None
    initial = stop
    risk = d*(entry-stop)
    exited = 0
    gross = fees = slip = funding = carry = 0.
    legs = []
    high,low = ('h','l') if d==1 else ('l','h')

    def close(price,units,reason):
        nonlocal gross,fees,slip,exited
        fraction = units/len(targets)
        gross += fraction*d*(price-entry)
        fees += fraction*(entry+price)*fee_bp/10000
        slip += fraction*(entry+price)*slip_bp/10000
        exited += units
        legs.append((b['t']+interval,reason,price,fraction))

    completed = []
    group = STEP//interval
    for i,b in enumerate(bars):
        if i and b['t']%HOUR==0:
            rate = rates.get(b['t'])
            if rate is None or not isfinite(rate):
                raise ValueError('missing funding')
            charge = d*b['o']*rate
            funding += charge*(1-exited/len(targets))
            carry += charge
            if policy.breakeven and exited:
                stop = d*max(d*stop,d*break_even(entry,d,cost,carry))
        # Never simulate touches on an empty minute carrying a prior price.
        if policy.trail and (i+1)%group==0:
            segment = [x for x in bars[i+1-group:i+1] if x.get('traded',True)]
            if not segment:
                raise ValueError('no trades in quarter')
            completed.append(dict(h=max(x['h'] for x in segment),l=min(x['l'] for x in segment),
                                  c=segment[-1]['c']))
        traded = b.get('traded',True)
        # Gaps fill at the worse open. Stop first when intrabar ordering is unknown.
        if traded and d*(b[low]-stop)<=0:
            close(d*min(d*b['o'],d*stop),len(targets)-exited,'SL')
            break
        while traded and exited<len(targets) and d*(b[high]-targets[exited])>=0:
            close(targets[exited],1,'TP'+str(exited+1))
        if exited==len(targets):
            break
        if i==len(bars)-1:
            close(b['c'],len(targets)-exited,'TIME')
            break
        # A changed stop first becomes active on the following candle.
        if exited and policy.breakeven:
            stop = d*max(d*stop,d*break_even(entry,d,cost,carry))
        if exited and policy.trail and len(completed)>=5 and (i+1)%group==0:
            level = trailing_level(rows[-15:]+completed,d)
            if level is not None:
                stop = d*max(d*stop,d*level)
    net = gross-fees-slip-funding
    return dict(entry=entry,initial_stop=initial,final_stop=stop,risk_pct=100*risk/entry,
                rr=ratios[1],exit_ms=legs[-1][0],reason=legs[-1][1],legs=legs,
                gross_r=gross/risk,fees_r=fees/risk,slippage_r=slip/risk,
                funding_r=funding/risk,net_r=net/risk,
                same_size_r=net/abs(entry-s['stop']))
