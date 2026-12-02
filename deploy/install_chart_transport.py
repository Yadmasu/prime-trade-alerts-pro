"""Install the coordinated Bot 3 transport into the existing VPS chart worker."""
from pathlib import Path
import os
import shutil
import tempfile

worker = Path("/home/linuxuser/YOYO-NEW/smart-whale/confirmed_delivery.py")
source = worker.read_text()
start = source.index("    original = scanner.post")
end = source.index("    scanner.post = paced", start) + len("    scanner.post = paced")
replacement = '''    import runpy
    transport = runpy.run_path("/opt/yoyo-prime/scanner.py", run_name="prime_transport")
    shared_post = transport["post"]
    shared_post.__globals__["RATE_DB"] = "/opt/yoyo-prime/hl-rate.sqlite3"
    scanner.post = shared_post'''
source = source[:start] + replacement + source[end:]
anchor = '    if not scanner.DRY_RUN:\n        await photo(session, f"{market.coin}'
if source.count(anchor) != 1:
    raise RuntimeError("Unexpected chart send path")
source = source.replace(anchor, '''    if not scanner.DRY_RUN:
        import runpy
        transport = runpy.run_path("/opt/yoyo-prime/scanner.py", run_name="prime_validation")
        untouched = transport["untouched_since_confirmation"]
        untouched.__globals__["post"] = scanner.post
        if not await untouched(session, market, signal):
            raise RuntimeError("Chart expired, TP1/SL touched or history incomplete")
        await photo(session, f"{market.coin}''')
compile(source, str(worker), "exec")
backup = worker.with_suffix(".py.before-shared-budget")
if backup.exists():
    raise RuntimeError("Existing backup requires checking current revision")
shutil.copy2(worker, backup)
with tempfile.NamedTemporaryFile(mode="w", dir=worker.parent, delete=False) as output:
    output.write(source)
shutil.copymode(worker, output.name)
os.replace(output.name, worker)
print("Chart transport installed and backup saved")
