"""Single-device diagnostic. Never invokes the strategy or sends an order."""
import asyncio
from contextlib import closing
import json
import os
import re
import prime_db
import time
import uuid

import notification_archive as archive
from tools.check_prime_iphone import api


def claim(path,code):
    # Stable per-test claim on the sender volume, with a random deep-link ID.
    if not re.fullmatch('[0-9]{4}',code):
        raise ValueError('invalid test')
    with closing(prime_db.connect(path)) as db, db:
        archive.ensure(db)
        db.execute('CREATE TABLE IF NOT EXISTS phone_tests(code TEXT PRIMARY KEY, id TEXT UNIQUE)')
        ident=uuid.uuid4().hex
        if not db.execute('INSERT OR IGNORE INTO phone_tests VALUES(?,?)',(code,ident)).rowcount:
            return None
        payload=dict(chart_id=ident,kind='test',title='PRIME TEST '+code)
        db.execute("INSERT INTO notifications(id,created,payload,status) VALUES(?,?,?,'prepared')",
                   (ident,int(time.time()),json.dumps(payload)))
        return payload


def test_record(path,ident,confirm=False):
    with closing(prime_db.connect(path)) as db, db:
        archive.ensure(db)
        row=db.execute("SELECT payload,status FROM notifications WHERE id=? AND status!='prepared'",
                       (ident,)).fetchone()
        if not row:
            return None
        data=json.loads(row[0])
        if data.get('kind')!='test':
            return None
        if not confirm and row[1]=='accepted':
            print(data['title']+' test record opened, device receipt unverified',flush=True)
        if confirm:
            changed=db.execute("""UPDATE notifications SET status='receipt confirmed',receipt=?
                          WHERE id=? AND status='accepted'""",(str(int(time.time())),ident)).rowcount
            if changed:
                print(data['title']+' receipt confirmed from test link',flush=True)
        status=db.execute('SELECT status FROM notifications WHERE id=?',(ident,)).fetchone()[0]
        return dict(title=data['title'],kind='test',status=status)


def status(path,dry,resolved):
    with closing(prime_db.connect(path)) as db:
        archive.ensure(db)
        scan=db.execute("SELECT max(at) FROM scans").fetchone()[0] if db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='scans'").fetchone() else None
        return dict(confirmed_receiver=os.getenv("ALERTS_VERIFIED")=="true",dry_run=dry, target_resolved=resolved,
                    sender_only=dry and os.getenv("PRIME_SENDER_ONLY")=="true", scanner_current=bool(
            scan and 0<=time.time()-scan<180),auto_trade=os.getenv('AUTO_TRADE')!='false',
            archive_ready=True)


def dispatch(path,code,app_id,key,phone,url):
    if not (key and phone and app_id and url=='https://prime-v6-staging-production.up.railway.app/'):
        raise ValueError('target or destination unavailable')
    data=claim(path,code)
    if not data:
        return 'duplicate suppressed'
    ident=data['chart_id']
    message=dict(app_id=app_id,target_channel='push',include_subscription_ids=[phone],
                 idempotency_key=str(uuid.UUID(ident)),ttl=900,
                 headings={'en':data['title']+' · NO TRADE'},
                 contents={'en':'Tap to confirm receipt and open Notification History.'},
                 web_url=url+'confirmed.html?signal='+ident+'&test=1',data=data)
    response=api('notifications',key,message)
    count=response.get('recipients')
    if not response.get('id') or (count is not None and (type(count)!=int or count!=1)):
        raise RuntimeError('test not accepted')
    archive.acknowledge(path,ident,response['id'])
    saved=archive.read(path,ident)
    if not saved or saved['status']!='accepted':
        raise RuntimeError('missing saved test')
    print(f'PRIME test {code} provider accepted, saved in sender history',flush=True)
    return 'accepted'


async def controlled_test(path,dry,app_id,key,phone,url):
    # Only a time-limited operator request on the dry-run sender can send one test.
    request=os.getenv('PRIME_CONTROL_TEST','')
    if not request or not dry or os.getenv('PRIME_ORIGIN') or os.getenv('AUTO_TRADE')!='false':
        return
    try:
        code,expires=request.split(':')
        if not 0<int(expires)-time.time()<=1800:
            return
        result=await asyncio.to_thread(dispatch,path,code,app_id,key,phone,url)
        print(f'PRIME test {code} result={result}',flush=True)
    except Exception as exc:
        print('PRIME controlled test unavailable',type(exc).__name__,getattr(exc,'code',''),flush=True)
