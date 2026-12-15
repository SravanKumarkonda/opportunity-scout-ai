import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parent.parent
output = root / "presentation"
output.mkdir(exist_ok=True)
flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
with (output / "preview.log").open("w") as log:
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "scripts.deck_preview:app", "--host", "127.0.0.1", "--port", "8017"], cwd=root, stdout=log, stderr=log, creationflags=flags)
    try:
        for _ in range(40):
            try:
                with urlopen("http://127.0.0.1:8017", timeout=1) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(.25)
        else:
            raise RuntimeError("Preview server did not start")
        browser = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
        result = subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--window-size=1440,960", "--virtual-time-budget=6000", f"--user-data-dir={output / '.preview' / 'edge'}", f"--screenshot={output / 'prototype-ui.png'}", "http://127.0.0.1:8017"], stdout=log, stderr=log, timeout=45, creationflags=flags)
        if not (output / "prototype-ui.png").exists():
            raise RuntimeError("Screenshot was not produced")
        print("Captured local prototype interface")
    finally:
        server.terminate()
        server.wait(timeout=10)
