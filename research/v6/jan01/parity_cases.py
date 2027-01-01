from replay_engine import *
from unittest.mock import patch
scanner.MIN_VOLUME_RATIO=1
def emit(m,h,f):
    with patch.object(scanner.time,'time',lambda:(m[-1]['t']+STEP)/1000):
        s=scanner.confirmed_signal(m,h,f)
    print(json.dumps([m,h,f,s],separators=(',',':')))

emit(*[[dict(zip('tohlcv',r)) for r in frame] for frame in json.loads(Path('sui_20261231.json').read_text())])
for path in sorted(Path('results').glob('*.new')):
    if not path.stat().st_size:continue
    rows=[dict(t=r['t'],**{k:float(r[k]) for k in 'ohlcv'}) for r in json.loads(Path(f'data/{path.stem}.json').read_text())]
    h,f=aggregate(rows,4),aggregate(rows,16)
    stamps={e['time'] for e in json.loads(path.read_text()) if 'signal' in e}
    stamps.update(range(START,END,3*86400000))
    for now in sorted(stamps):
        i=len(rows)-(END-now)//STEP
        emit(rows[i-1248:i],[r for r in h if r['t']+STEP*4<=now][-408:],[r for r in f if r['t']+STEP*16<=now][-270:])
