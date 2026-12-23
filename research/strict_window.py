"""Run from a directory containing original venue candleSnapshot files."""
import json,sys
from pathlib import Path
from collections import Counter
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import replay_market as replay
from entry_rules import structure_ok

def audit(end,days):
    stop=replay.s.stop_for
    gates,late=Counter(),Counter()
    symbols,excluded,trades=[],{},[]
    def observe(rows,side,entry,atr):
        result=stop(rows,side,entry,atr)
        late['structure_failed' if not structure_ok(rows,side) else 'over_stop_cap' if result is None else 'passed_stop']+=1
        return result
    with patch.object(replay.s,'stop_for',observe):
        for file in sorted(Path('.').glob('*15m.json')):
            symbol=file.name[:-8]
            if json.loads(file.read_text())==[]:
                excluded[symbol]='no closed bars'
                continue
            result=replay.evaluate(symbol,end,days)
            symbols.append(symbol)
            gates.update(result['counts'])
            trades.extend(result['trades'])
    if not symbols:raise ValueError('No input data')
    return dict(venue='Hyperliquid',strategy='PRIME',end_ms=end,days=days,symbols=symbols,excluded=excluded,
        scheduled_bars=len(symbols)*days*96,rejections=gates,hourly_breakdown=late,closed=len(trades),
        performance_by_symbol={s:replay.costs.stats([t for t in trades if t['symbol']==s]) for s in symbols} if trades else None,
        limitations='Historical order books, open interest and actual execution are unavailable.')
if __name__=='__main__':
    print(json.dumps(audit(int(sys.argv[1]),int(sys.argv[2])),indent=2))
