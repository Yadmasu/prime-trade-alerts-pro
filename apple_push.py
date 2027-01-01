"""Single-owner Web Push on the Railway sender. No order or billing API."""
import base64
from contextlib import closing
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time

import prime_db
import requests
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid
from pywebpush import webpush

import notification_archive as archive
import push_control

ORIGIN = 'https://prime-v6-staging-production.up.railway.app'


def setup(db):
    db.execute('''CREATE TABLE IF NOT EXISTS apple_device(
      slot INTEGER PRIMARY KEY CHECK(slot=1), secret BLOB, active TEXT,
      pending TEXT, proof TEXT, test_id TEXT, started INTEGER DEFAULT 0)''')
    db.execute('CREATE TABLE IF NOT EXISTS apple_sent(id TEXT PRIMARY KEY)')
    if not db.execute('SELECT 1 FROM apple_device').fetchone():
        key = ec.generate_private_key(ec.SECP256R1())
        raw = key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption())
        db.execute('INSERT OR IGNORE INTO apple_device(slot,secret) VALUES(1,?)',(raw,))


def config(path):
    with closing(sqlite3.connect(path)) as db, db:
        setup(db)
        secret,active = db.execute('SELECT secret,active FROM apple_device').fetchone()
    key = ser.load_pem_private_key(secret,None)
    public = key.public_key().public_bytes(ser.Encoding.X962,ser.PublicFormat.UncompressedPoint)
    return dict(publicKey=base64.urlsafe_b64encode(public).decode().rstrip('='),paired=bool(active))


def validate(sub):
    if not isinstance(sub,dict) or not re.fullmatch(
            r'https://web\.push\.apple\.com/[A-Za-z0-9_./=~-]{10,2048}',str(sub.get('endpoint',''))):
        raise ValueError('Apple endpoint required')
    keys=sub.get('keys')
    if not isinstance(keys,dict):
        raise ValueError()
    for name,size in [('p256dh',65),('auth',16)]:
        val=keys.get(name)
        if not isinstance(val,str) or not re.fullmatch('[A-Za-z0-9_-]{20,90}={0,2}',val):
            raise ValueError()
        raw=base64.urlsafe_b64decode(val+'==')
        if len(raw)!=size:
            raise ValueError()
        if name=='p256dh':
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),raw)
    return json.dumps(dict(endpoint=sub['endpoint'],keys={k:keys[k] for k in ('auth','p256dh')}),sort_keys=True)


class Direct(requests.Session):
    def request(self,*args,**kwargs):
        kwargs['allow_redirects']=False
        return super().request(*args,**kwargs)


def deliver(path,target,message,ttl):
    with closing(sqlite3.connect(path)) as db:
        secret=db.execute('SELECT secret FROM apple_device').fetchone()[0]
    try:
        with Direct() as client:
            response=webpush(json.loads(target),data=json.dumps(message),
                vapid_private_key=Vapid.from_pem(secret),vapid_claims={'sub':ORIGIN},
                ttl=ttl,timeout=7,headers={'Topic':message['id']},requests_session=client)
        return response.status_code in (200,201,202)
    except Exception as exc:
        code=getattr(getattr(exc,'response',None),'status_code',None)
        print('Apple Web Push failed',type(exc).__name__,code,flush=True)
        if code in (404,410):
            with closing(sqlite3.connect(path)) as db,db:
                db.execute('UPDATE apple_device SET active=NULL WHERE active=?',(target,))
        return False


def device(path,data,dry):
    action=data.get('action')
    target=validate(data.get('subscription'))
    with closing(sqlite3.connect(path)) as db,db:
        setup(db)
        db.execute('UPDATE apple_device SET pending=NULL,proof=NULL WHERE pending IS NOT NULL AND started<?',
                   (int(time.time())-900,))
        active,pending,started=db.execute('SELECT active,pending,started FROM apple_device').fetchone()
        if action=='check':
            return dict(matched=active==target,pending=pending==target)
        if action=='remove':
            db.execute('UPDATE apple_device SET active=NULL WHERE active=?',(target,))
            db.execute('UPDATE apple_device SET pending=NULL,proof=NULL WHERE pending=?',(target,))
            return dict(removed=True)
        if action!='test' or not dry or os.getenv('AUTO_TRADE')!='false':
            return dict(error='blocked')
        if time.time()-started<90:
            return dict(error='cooldown')
        db.execute('UPDATE apple_device SET started=?,pending=NULL,proof=NULL,test_id=NULL',(int(time.time()),))
    for _ in range(10):
        item=push_control.claim(path,str(1000+secrets.randbelow(9000)))
        if item:
            break
    if not item:
        return dict(error='busy')
    ident=item['chart_id']
    proof=secrets.token_hex(24)
    with closing(sqlite3.connect(path)) as db,db:
        db.execute('UPDATE apple_device SET pending=?,proof=?,test_id=?',
                   (target,hashlib.sha256(proof.encode()).hexdigest(),ident))
        db.execute('INSERT INTO apple_sent VALUES(?)',(ident,))
    ok=deliver(path,target,dict(id=ident,title=item['title']+' · NO TRADE',
               body='Tap to confirm this iPhone for PRIME V6.',proof=proof),900)
    if not ok:
        with closing(sqlite3.connect(path)) as db,db:
            db.execute('UPDATE apple_device SET pending=NULL,proof=NULL WHERE test_id=?',(ident,))
        return dict(error='delivery')
    archive.acknowledge(path,ident,'apple-webpush')
    print(item['title']+' Apple push accepted, awaiting tap',flush=True)
    return dict(accepted=item['title'])


def confirm(path,ident,proof):
    with closing(sqlite3.connect(path)) as db,db:
        setup(db)
        if not db.in_transaction:
            db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM apple_sent WHERE id=?',(ident,)).fetchone():
            return None
        if not db.execute("SELECT 1 FROM notifications WHERE id=? AND status='accepted'",(ident,)).fetchone():
            return False
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='probes'").fetchone():
            challenge=db.execute('SELECT digest FROM probes WHERE id=? AND expires>?',(ident,int(time.time()))).fetchone()
            if challenge and isinstance(proof,str) and hmac.compare_digest(challenge[0],hashlib.sha256(proof.encode()).hexdigest()):
                db.execute("UPDATE notifications SET status='receipt confirmed',receipt=? WHERE id=?",(str(int(time.time())),ident))
                print('Paired probe receipt verified',flush=True)
                return True
        row=db.execute('SELECT proof FROM apple_device WHERE test_id=? AND started>=? AND pending IS NOT NULL',
                       (ident,int(time.time())-900)).fetchone()
        if not row or not isinstance(proof,str) or not hmac.compare_digest(row[0],hashlib.sha256(proof.encode()).hexdigest()):
            return False
        db.execute('UPDATE apple_device SET active=pending,pending=NULL,proof=NULL')
        db.execute("UPDATE notifications SET status='receipt confirmed',receipt=? WHERE id=?",(str(int(time.time())),ident))
        print('Apple Web Push receipt confirmed and device mapped',flush=True)
        return True


def signal(path,ident,title,body,ttl):
    with closing(sqlite3.connect(path)) as db,db:
        setup(db)
        target=db.execute('SELECT active FROM apple_device').fetchone()[0]
        if not target or not db.execute('INSERT OR IGNORE INTO apple_sent VALUES(?)',(ident,)).rowcount:
            return False
    if not deliver(path,target,dict(id=ident,title=title,body=body),ttl):
        return False
    archive.acknowledge(path,ident,'apple-webpush')
    return True


def paired_probe(path,code,side=None):
    """Single-use receipt challenge. Never overwrite active or pending pairing."""
    if os.getenv('AUTO_TRADE')!='false' or not re.fullmatch('[0-9]{4}',code):
        return
    with closing(prime_db.connect(path)) as db,db:
        setup(db)
        target=db.execute('SELECT active FROM apple_device').fetchone()[0]
        if not target:
            print('No paired Apple target',flush=True)
            return
    item=push_control.claim(path,code)
    if not item:return
    ident=item['chart_id']
    proof=secrets.token_hex(24)
    with closing(prime_db.connect(path)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS probes(id TEXT PRIMARY KEY,digest TEXT,expires INTEGER)')
        db.execute('INSERT INTO probes VALUES(?,?,?)',(ident,hashlib.sha256(proof.encode()).hexdigest(),int(time.time())+900))
        db.execute('INSERT INTO apple_sent VALUES(?)',(ident,))
    title=item['title']+' · NO TRADE'
    body='Tap and select Confirm receipt to verify alert delivery.'
    if side in ('LONG','SHORT'):
        title+=f' · CONFIRMED ENTRY {side}'
        levels='SL 98 | TP1 104 | TP2 106 | TP3 108' if side=='LONG' else 'SL 102 | TP1 96 | TP2 94 | TP3 92'
        body='TEST ONLY | ENTRY 100 | '+levels+' | Tap to confirm receipt.'
    ok=deliver(path,target,dict(id=ident,title=title,body=body,proof=proof),900)
    if ok: archive.acknowledge(path,ident,'apple-webpush')
    print(item['title'],'provider accepted',ok,flush=True)
