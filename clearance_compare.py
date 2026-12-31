"""Count valid structural setups rejected by the former fixed-distance veto."""
from pathlib import Path
import json
import sys
from replay_market import load
from target_replay import END
from entry_rules import clear_path


def audit(groups):
    total=blocked=structural=0
    for g in groups:
        if not g['events']:continue
        h=load(g['symbol'],'1h',3600000,END)
        for sym,t,s in g['events']:
            d=1 if s['side']=='LONG' else -1
            hours=[r for r in h if r['t']+3600000<=t][-24:]
            entry=s['entry']
            risk=max(abs(entry-s['stop']),entry*.015)
            total+=1
            blocked+=not clear_path(hours,s['side'],entry,entry+d*2*risk)
            structural+=not clear_path(hours,s['side'],entry,s['tp1'])
    return dict(structural_events=total,fixed_2R_obstructed=blocked,structural_tp1_obstructed=structural)


if __name__=='__main__':
    print(json.dumps(audit(map(json.loads,Path(sys.argv[1]).read_text().splitlines()))))
