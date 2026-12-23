import re, tempfile, unittest
from pathlib import Path
from aiohttp.test_utils import TestClient,TestServer
import history,portal

class PortalAssets(unittest.IsolatedAsyncioTestCase):
    async def test_public_scripts_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'history.sqlite3'
            for attempt in range(2):
                app=history.application(db,'')
                portal.install(app,db,'https://example.org')
                async with TestClient(TestServer(app)) as client:
                    if not attempt:
                        history.record_scan(db,10,0,True,0)
                    health=await (await client.get('/api/health')).json()
                    self.assertEqual(health['scan']['markets'],10)
                    html=await (await client.get('/')).text()
                    scripts=re.findall(r'<script[^>]* src="([^"]+)"',html)
                    self.assertIn('chart-patterns.js',scripts)
                    for script in scripts:
                        if script.startswith('https://'): continue
                        resp=await client.get('/'+script)
                        self.assertEqual(resp.status,200,script)
                        self.assertIn('javascript',resp.content_type)
                        self.assertTrue(await resp.read())
                    for uri in ('/portal.py','/scanner.py','/history.sqlite3','/api/history','/api/dashboard'):
                        self.assertIn((await client.get(uri)).status,(401,403,404))
