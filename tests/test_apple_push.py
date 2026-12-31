import base64
import secrets
import sqlite3
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric import ec
import pytest
import apple_push as push
import notification_archive as archive


def sample():
    enc=lambda b:base64.urlsafe_b64encode(b).decode().rstrip('=')
    point=ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        push.ser.Encoding.X962,push.ser.PublicFormat.UncompressedPoint)
    return dict(endpoint='https://web.push.apple.com/'+secrets.token_hex(30),
                keys=dict(p256dh=enc(point),auth=enc(secrets.token_bytes(16))))


def test_owner_and_delivery(tmp_path,monkeypatch):
    path=tmp_path/'push.db'
    sub=sample()
    def request(action='test',dry=True):
        return push.device(path,dict(action=action,subscription=sub),dry)
    assert push.config(path)==push.config(path)
    monkeypatch.setenv('AUTO_TRADE','true')
    assert request()['error']=='blocked'
    monkeypatch.setenv('AUTO_TRADE','false')
    assert request(dry=False)['error']=='blocked'
    with patch.object(push.Direct,'post') as post:
        post.return_value.status_code=201
        assert push.deliver(path,push.validate(sub),dict(id='b'*32),120)
        assert post.call_count==1
    with patch.object(push,'deliver',return_value=True) as send:
        assert request()['accepted']
        assert request()['error']=='cooldown'
        assert send.call_count==1
        msg=send.call_args.args[2]
        assert request('check')==dict(matched=False,pending=True)
        assert not push.confirm(path,msg['id'],'bad')
        assert msg['proof'] not in str(archive.read(path))
        assert push.confirm(path,msg['id'],msg['proof'])
        assert not push.confirm(path,msg['id'],msg['proof'])
        assert request('check')['matched']
        assert not push.device(path,dict(action='check',subscription=sample()),True)['matched']
        assert push.signal(path,'a'*32,'title','body',90)
        assert not push.signal(path,'a'*32,'title','body',90)
        assert send.call_count==2
        request('remove')
        assert not push.config(path)['paired']


def test_host(tmp_path):
    for value in ('http://web.push.apple.com/abcdefghijk','https://web.push.apple.com.evil/abcdefghijk',
                  'https://localhost/abcdefghijk','https://web.push.apple.com@localhost/abcdefghijk'):
        with pytest.raises(ValueError):
            push.validate(dict(sample(),endpoint=value))


def test_dashboard_to_private_sender(tmp_path,monkeypatch):
    import asyncio, history, portal, aiohttp
    from aiohttp.test_utils import TestClient,TestServer
    async def run():
        monkeypatch.setenv('PUSH_STATUS_TOKEN',secrets.token_hex(32))
        monkeypatch.delenv('PRIME_ORIGIN',raising=False)
        monkeypatch.setenv('AUTO_TRADE','false')
        path=tmp_path/'sender.db'
        dash=tmp_path/'dash.db'
        portal.provision(dash,'owner','mock account password')
        app=history.application(dash,'')
        portal.install(app,dash,push.ORIGIN)
        runner=await archive.start_worker(path)
        original=aiohttp.ClientSession._request
        async def redirect(self,method,url,**kw):
            return await original(self,method,str(url).replace('prime-trade-alerts-pro.railway.internal','127.0.0.1'),**kw)
        monkeypatch.setattr(aiohttp.ClientSession,'_request',redirect)
        try:
            async with TestClient(TestServer(app)) as client:
                h=dict(Origin=push.ORIGIN)
                endpoint='/api/device'
                data=dict(action='test',subscription=sample())
                assert (await client.post(endpoint,json=data)).status==403
                assert (await client.post(endpoint,json=data,headers=h)).status==401
                assert (await (await client.get('/api/push-status')).json())['apple']['publicKey']
                auth=await client.post('/api/login',headers=h,json=dict(name='owner',password='mock account password'))
                h['Cookie']='__Host-prime='+auth.cookies['__Host-prime'].value
                with patch.object(push,'deliver',return_value=True) as send:
                    assert (await (await client.post(endpoint,json=data,headers=h)).json())['accepted']
                    msg=send.call_args.args[2]
                route='/api/test-only/'+msg['id']
                assert (await client.post(route,json={},headers=h)).status==403
                result=await client.post(route,json={'proof':msg['proof']},headers=h)
                assert (await result.json())['status']=='receipt confirmed'
                assert (await (await client.get('/api/push-status')).json())['apple']['paired']
                assert (await (await client.post(endpoint,json=dict(data,action='check'),headers=h)).json())['matched']
        finally:
            await runner.cleanup()
    asyncio.run(run())
