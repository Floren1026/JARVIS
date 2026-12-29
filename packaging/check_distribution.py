"""Check distribution metadata and the actual PowerShell verification path, without installing."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "dist/JARVIS-0.2.0-alpha-win64.exe"
REPO = "https://github.com/Floren1026/JARVIS"


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path, repository=REPO):
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", "install.ps1",
         "-VerifyOnly", "-Repository", repository, "-InstallerPath", str(path)],
        cwd=ROOT, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=90,
    )


def check():
    pin = digest(ROOT / "install.ps1")
    installer = digest(ASSET)
    script = (ROOT / "install.ps1").read_text(encoding="ascii")
    assert installer == ASSET.with_suffix(".exe.sha256").read_text().split()[0]
    assert installer in script and REPO in script
    assert sha256(subprocess.check_output(["git", "show", ":install.ps1"], cwd=ROOT)).hexdigest() == pin
    prompt = (ROOT / "AI_INSTALL.md").read_text(encoding="utf8")
    blocks = re.findall(r"\x60{3}text\n(.*?)\x60{3}", prompt, re.S)
    assert len(blocks) == 2
    for part in blocks:
        assert all(term in part for term in (installer, pin, ASSET.name, REPO, "v0.2.0-alpha", "-Launch"))
    for doc in ("README.md", "README.en.md", "GUIDE.zh-CN.md"):
        content = (ROOT / doc).read_text(encoding="utf8")
        for link in re.findall(r"\]\(([^)]+)\)", content):
            if not link.startswith(("https://", "http://", "#")):
                assert (ROOT / link).is_file(), link
    assert verify(ASSET, REPO + "-other").returncode != 0
    mismatch = verify(ROOT / "JARVIS.exe")
    assert mismatch.returncode != 0 and b"SHA-256 mismatch" in mismatch.stderr, mismatch.stderr
    ok = verify(ASSET)
    assert ok.returncode == 0 and b"VERIFIED" in ok.stdout, ok.stderr
    print("PASS: links, Git bytes, bilingual prompts, installer hash, rejected wrong repo and wrong binary")


def offline():
    from zipfile import ZipFile, ZIP_STORED
    prompt = ROOT / "AI_INSTALL_LOCAL.md"
    script = ROOT / "install.ps1"
    guide = ROOT / "dist/内测指南-0.2.0.txt"
    text = prompt.read_text(encoding="utf8")
    assert digest(script) in text and digest(ASSET) in text
    bundle = ASSET.with_name("JARVIS-0.2.0-alpha-offline.zip")
    files = (ASSET, script, prompt, guide, ASSET.with_suffix(".exe.sha256"))
    with ZipFile(bundle, "x", compression=ZIP_STORED) as z:
        for item in files:
            z.write(item, item.name)
    with ZipFile(bundle) as z:
        assert z.testzip() is None
        assert z.namelist() == [item.name for item in files]
    print(bundle.name, digest(bundle))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    check()
    if args.offline:
        offline()
