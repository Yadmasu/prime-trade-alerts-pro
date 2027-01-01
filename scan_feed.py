"""Summarize a single atomic scanner cycle for authenticated clients."""
from entry_rules import valid_levels

ERRORS = ('stale_', 'market_data_error', 'incomplete_', 'unclosed_', 'insufficient_', 'unclassified')


def feed(report, now):
    markets = report['markets']
    excluded = {k: v['excluded'] for k,v in markets.items() if v['excluded']}
    eligible = {k: v for k,v in markets.items() if k not in excluded}
    deferred = sum(v.get('result') in (None,'deferred') for v in eligible.values())
    unavailable = {k:v['result'] for k,v in eligible.items()
                   if str(v.get('result')).startswith(ERRORS)}
    evaluated = len(eligible)-deferred-len(unavailable)
    stale = not 0 <= now-report['at_ms'] < 120000
    dry = report.get('dry') is not False
    signals = []
    seen = set()
    if not stale and not dry:
        for s in report.get('signals',[]):
            market = s.get('market')
            close = s.get('confirmed_at')
            expiry = s.get('expires_at')
            verified = s.get('verified_ms')
            if (market in seen or market not in eligible or market in unavailable
                    or eligible[market].get('result') in (None,'deferred')
                    or not valid_levels(s) or s.get('status')!='Active'
                    or not all(type(x) is int for x in (close,expiry,verified,s.get('candle')))
                    or close%900000 or close!=s['candle']+900000
                    or expiry-close not in (300000,900000,1800000)
                    or not close<=verified<=now<expiry or now-verified>=60000):
                continue
            seen.add(market)
            signals.append(s)
    return dict(now=now,at_ms=report['at_ms'],dry=dry,stale=stale,
                discovered=len(markets),eligible=len(eligible),excluded=excluded,
                evaluated=evaluated,deferred=deferred,unavailable=unavailable,
                incomplete_sources=report['directory_errors'],duration_s=report['duration_s'],
                setups=[] if stale else report.get('setups',[]),signals=signals,confirmed=len(signals))
