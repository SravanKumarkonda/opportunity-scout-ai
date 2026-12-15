"""Install a checksum-verified portable Node LTS inside this project."""
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile

root = Path(__file__).resolve().parent.parent / ".tools"
root.mkdir(exist_ok=True)
with urllib.request.urlopen("https://nodejs.org/dist/index.json", timeout=30) as response:
    releases = json.load(response)
release = next(item for item in releases if item.get("lts") and "win-x64-zip" in item["files"])
version = release["version"]
filename = f"node-{version}-win-x64.zip"
base = f"https://nodejs.org/dist/{version}/"
with urllib.request.urlopen(base + "SHASUMS256.txt", timeout=30) as response:
    checksums = response.read().decode()
expected = next(line.split()[0] for line in checksums.splitlines() if line.split()[-1] == filename)
archive = root / filename
urllib.request.urlretrieve(base + filename, archive)
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected, "Node checksum mismatch"
with zipfile.ZipFile(archive) as zipped:
    for member in zipped.infolist():
        target = (root / member.filename).resolve()
        if not target.is_relative_to(root.resolve()):
            raise ValueError("Unsafe archive entry")
    zipped.extractall(root)
(root / "node-path.txt").write_text(str(root / f"node-{version}-win-x64"), encoding="utf-8")
print(f"Installed verified Node {version} in {root}")
