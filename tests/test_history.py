import unittest,tempfile
from pathlib import Path
from aiohttp.test_utils import TestClient,TestServer
import history
class History(unittest.IsolatedAsyncioTestCase):
    async def test_private(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"archive.db"
            history.record_scan(p,140,7,True,1)
            for token in ("","x"*32):
                async with TestClient(TestServer(history.application(p,token))) as c:
                    self.assertEqual((await c.get("/api/history")).status,401)
                    response=await c.get("/api/history",headers={"Authorization":"Bearer "+"x"*32})
                    self.assertEqual(response.status,200 if token else 401)
                    if token:
                        data=await response.json()
                        self.assertEqual(data["provider_accepted"],[])
                        self.assertEqual(data["scans"][0]["deferred"],7)
                        self.assertIn("no-store",response.headers["Cache-Control"])
