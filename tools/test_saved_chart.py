"""Local mobile-width integration test. No provider calls, orders or live DB writes.

Run from checkout with PYTHONPATH=. python tools/test_saved_chart.py /snapshot/folder
Requires Playwright and Chromium. Uses a historical holdout signal.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright
import history
import notification_archive
import portal
import scanner


def fixture(folder,side):
    events=json.loads((folder/'events.json').read_text())
    symbol,t,s=next(e for e in events if e[2]['volume']>=1.5 and e[2]['side']==side)
    raw=json.loads((folder/(symbol+'15m.json')).read_text())
    rows=[dict(t=r['t'],**{k:float(r[k]) for k in 'ohlcv'}) for r in raw if r['t']<t][-1248:]
    digest=hashlib.sha256(b''.join(struct.pack('>6d',*(r[k] for k in 'tohlcv')) for r in rows))
    s.update(chart_id=digest.hexdigest()[:32],market=symbol,first=rows[0]['t'],
             size_decimals=2,anchor=scanner.session_anchor(s['candle']),history_hash=digest.hexdigest())
    return s,rows


async def main(folder,side):
    s,rows=fixture(folder,side)
    with TemporaryDirectory() as temp,patch.dict(os.environ,PUSH_STATUS_TOKEN=''):
        path=Path(temp)/'test.sqlite3'
        user=dict(name='test',password='temporary test login')
        origin='https://example.invalid'
        portal.provision(path,**user)
        notification_archive.prepare(path,s,rows)
        notification_archive.acknowledge(path,s['chart_id'],'local-fixture')
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'))
            for attempt in range(2):
                app=history.application(path,'')
                portal.install(app,path,origin)
                async with TestServer(app) as server:
                    context=await browser.new_context(viewport={'width':390,'height':844},is_mobile=True)
                    base=str(server.make_url('/'))
                    response=await context.request.post(base+'api/login',headers={'Origin':origin},data=user)
                    assert response.status==200
                    cookie=response.headers['set-cookie'].split(';')[0].split('=',1)[1]
                    page=await context.new_page()
                    async def route(request_route):
                        if request_route.request.url.startswith(base):
                            await request_route.continue_(headers={**request_route.request.headers,
                                                                  'Cookie':'__Host-prime='+cookie})
                        else:
                            await request_route.abort()
                    await page.route('**/*',route)
                    await page.goto(base+'account.html#notifications')
                    link=page.locator('#receipts a').filter(has_text=s['market']+' '+s['side'])
                    await link.click()

                    await page.wait_for_function('document.getElementById("status").hidden || document.querySelector("#status button")')
                    status=await page.locator('#status').text_content()
                    assert await page.locator('#status').is_hidden(),status
                    assert await page.locator('#side').inner_text()=='CONFIRMED '+s['side']
                    assert 'Expired' in await page.locator('#time').inner_text()
                    assert await page.locator('#market').inner_text()==s['market']+' / 15m'
                    assert await page.locator('#levels dt').all_text_contents()==['ENTRY','SL','TP1','TP2','TP3']
                    import math
                    digits=max(0,min(6-s['size_decimals'],4-math.floor(math.log10(s['entry']))))
                    values=await page.locator('#levels dd').all_text_contents()
                    for text,k in zip(values,['entry','stop','tp1','tp2','tp3']):
                        assert abs(float(text)-s[k])<=.51*10**(-digits),(text,k,s[k])
                    assert await page.locator('#plot').get_attribute('viewBox')

                    print('Verified saved chart and expiry with fresh browser and server',side,attempt+1)
                    await context.close()
            await browser.close()


if __name__=='__main__':
    for side in ('LONG','SHORT'):
        asyncio.run(main(Path(sys.argv[1]),side))
