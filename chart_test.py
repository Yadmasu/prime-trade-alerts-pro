"""One explicit, expiring, idempotent Apple chart diagnostic. Never a trade."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import struct
import time
import zlib
import apple_push
import notification_archive as archive
import prime_db


def packet():
    m,h,f=json.loads(Path(__file__).with_name("sui_20261231.json").read_text())
    assert m[-1][0]==1798720200000 and m[-1][4]==0.57318
    rows=[dict(zip('tohlcv',b)) for b in m]
    anchor=1798704000000
    session=[b for b in rows if b['t']>=anchor]
    digest=hashlib.sha256(b''.join(struct.pack('>6d',*r) for r in m)).hexdigest()
    ranges=[max(b[2]-b[3],abs(b[2]-a[4]),abs(b[3]-a[4])) for a,b in zip(h[-15:-1],h[-14:])]
    atr=sum(ranges)/14
    stop=min(min(b[3] for b in h[-6:])-.1*atr,m[-1][4]-1.5*atr)
    return dict(kind="chart_test",title="SUI 0745 · TEST ONLY · WAIT",chart_id=secrets.token_hex(16),
                market="SUI",side="LONG",first=m[0][0],candle=m[-1][0],anchor=anchor,size_decimals=1,
                history_hash=digest,quality=7,status="WAIT",expires_at=1798721100000,
                entry=m[-1][4],stop=stop,tp1=.57333,tp2=.57619,tp3=.57745,
                orh=max(b['h'] for b in session[:2]),orl=min(b['l'] for b in session[:2]),
                anchored_vwap=sum((b['h']+b['l']+b['c'])/3*b['v'] for b in session)/sum(b['v'] for b in session)),rows


def run(path,dry):
    try:
        if not (dry and os.getenv('AUTO_TRADE')=='false' and os.getenv('PRIME_SENDER_ONLY')=='true'
                and 0<int(os.getenv('PRIME_CHART_TEST_UNTIL','0'))-time.time()<=900):
            return False
        signal,rows=packet()
        ident=signal['chart_id']
        with prime_db.transaction(path) as db:
            archive.ensure(db)
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT active FROM apple_device').fetchone()[0]:
                print('SUI test skipped: no paired destination',flush=True)
                return False
            if db.execute("SELECT 1 FROM notifications WHERE json_extract(payload,'$.kind')='chart_test' AND json_extract(payload,'$.candle')=?", (signal['candle'],)).fetchone():
                print('SUI chart test already claimed',flush=True)
                return False
            db.execute("INSERT INTO notifications(id,created,payload,candles,status) VALUES(?,?,?,?,'prepared')",
                       (ident,int(time.time()),json.dumps(signal,allow_nan=False),zlib.compress(json.dumps(rows).encode())))
        sent=apple_push.signal(path,ident,signal['title'],'Dec 31, 7:45 AM ET · Tap to verify the archived 15m chart. No trade.',900)
        record=archive.read(path,ident)
        print('SUI chart test Apple accepted=',sent,'archive=',record['status'],'candles=',len(record['candles']),flush=True)
        return sent
    except Exception as exc:
        print('SUI chart test unavailable',type(exc).__name__,flush=True)
        return False
