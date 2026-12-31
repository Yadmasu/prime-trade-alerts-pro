"""Local mobile-width integration test. No provider calls, orders or live DB writes.

Run from checkout with PYTHONPATH=. python tools/test_chart_receipt.py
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


async def main(folder,side):
    import chart_test,prime_db,apple_push,time
    with TemporaryDirectory() as temp,patch.dict(os.environ,PUSH_STATUS_TOKEN=''):
        path=Path(temp)/'test.sqlite3'
        user=dict(name='test',password='temporary test login')
        origin='https://example.invalid'
        portal.provision(path,**user)
        with prime_db.transaction(path) as db:
            apple_push.setup(db)
            db.execute("UPDATE apple_device SET active='mock'")
        with patch.dict(os.environ,PRIME_SENDER_ONLY='true',PRIME_CHART_TEST_UNTIL=str(int(time.time())+60),AUTO_TRADE='false'),patch.object(apple_push,'deliver',return_value=True):
            assert chart_test.run(path,True)
        s=notification_archive.read(path)['events'][0]['signal']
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
                    if not attempt:
                        await page.goto(base+'confirmed.html?signal='+s['chart_id'])
                    else:
                        await page.goto(base+'account.html#notifications')
                        await page.locator('#receipts a').filter(has_text=s['title']).click(timeout=4000)
                    await page.locator('#levels dd').first.wait_for(timeout=4000)
                    assert 'TEST ONLY' in await page.locator('#side').inner_text()
                    assert 'WAIT' in await page.locator('#side').inner_text()
                    assert '12:45 UTC' in await page.locator('#time').inner_text()
                    assert await page.locator('#exchange').is_hidden()
                    assert await page.locator('#market').inner_text()==s['market']+' / 15m'
                    assert await page.locator('#levels dt').all_text_contents()==['ENTRY','SL','TP1','TP2','TP3']
                    import math
                    digits=max(0,min(6-s['size_decimals'],4-math.floor(math.log10(s['entry']))))
                    values=await page.locator('#levels dd').all_text_contents()
                    for text,k in zip(values,['entry','stop','tp1','tp2','tp3']):
                        assert abs(float(text)-s[k])<=.51*10**(-digits),(text,k,s[k])
                    assert await page.locator('#plot').get_attribute('viewBox')

                    print('Verified saved test chart with fresh browser and server',side,attempt+1)
                    await context.close()
            await browser.close()


if __name__=='__main__':
    asyncio.run(main(None,'SUI test'))
