"""Build an offline Windows distribution from an installed development environment."""
import argparse
import os
import shutil
import subprocess
from pathlib import Path
import tempfile
import zipfile

root = Path(__file__).resolve().parents[1]
runtime = root / ".runtime"
dist = root / "dist"
version = "0.2.0"
revision = "3470c4b9a7ad958cab67fdac4e20fc07449b2149"


def copytree(src, dest, excludes=()):
    # Only immutable dependencies. Copy rather than linking into a developer install.
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".env*", "*.sqlite*", "*.log",
                                  ".lock", "__editable__*", "direct_url.json", *excludes)
    shutil.copytree(src, dest, ignore=skip)


def dependencies(stage):
    rt = stage / ".runtime"
    home = runtime / "hermes-agent"
    actual = subprocess.check_output(["git","-C",home,"rev-parse","HEAD"],text=True).strip()
    if actual != revision:
        raise ValueError("Unexpected Hermes revision")
    archive = stage.parent / "hermes.zip"
    subprocess.run(["git","-C",home,"archive","-o",archive,revision],check=True)
    with zipfile.ZipFile(archive) as source:
        for item in source.infolist():
            path = Path(item.filename)
            if path.parts[0] in {"website","tests","tests-js","node_modules",".github","evals","web","apps","ui-tui","optional-skills"}:
                continue
            if path.suffix.lower() != ".wav" and not any(part.startswith(".") for part in path.parts):
                source.extract(item, rt / "hermes-agent")
    base = runtime / "python/cpython-3.14-windows-x86_64-none"
    python = rt / "python"
    python.mkdir(parents=True)
    for name in ("python.exe","pythonw.exe","python3.dll","python314.dll","vcruntime140.dll",
                 "vcruntime140_1.dll","LICENSE.txt"):
        shutil.copy2(base/name, python/name)
    copytree(base/"DLLs", python/"DLLs")
    copytree(base/"Lib",python/"Lib",("site-packages",))
    site = python/"Lib/site-packages"
    copytree(runtime/"hermes-runtime/Lib/site-packages",site)
    (site/"hermes.pth").write_text("../../../hermes-agent\n",encoding="ascii")
    for name in ("client-libs","automation","voice-libs"):
        copytree(runtime/name,rt/name,("Scripts",))
    speech = rt/"speech"
    speech.mkdir()
    for name in ("model.int8.onnx","tokens.txt","LICENSE","silero_vad_v5.onnx"):
        shutil.copy2(runtime/"speech"/name, speech/name)
    for name in ("kokoro-int8-multi-lang-v1_1","vits-melo-tts-zh_en"):
        copytree(runtime/"speech"/name,speech/name)
    files = [p for p in stage.rglob("*") if p.is_file()]
    print(len(files),"dependency files,",sum(f.stat().st_size for f in files)//1048576,"MiB",flush=True)
    for f in files:
        if f.name in ("identity.json","assistant.sqlite3","reminders.sqlite3",".env") or f.suffix in (".wav",".sqlite3",".log",".pyc"):
            raise ValueError(f"Unexpected file {f.relative_to(stage)}")
    subprocess.run([python/"python.exe","-I","-B","-c",
        "import win32crypt,openai,importlib.util,sys; from pathlib import Path; "
        "path=Path(importlib.util.find_spec('run_agent').origin); print(path); "
        "assert path.parent==Path(sys.executable).parents[1]/'hermes-agent'"],check=True,cwd=stage)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare",action="store_true")
    parser.add_argument("--reuse",type=Path)
    args=parser.parse_args()
    if args.reuse:
        stage=args.reuse.resolve()
        if stage.parent.parent != runtime or stage.name!="payload" or not (stage.parent/"ready").is_file():
            raise SystemExit("Use a successfully prepared dependency directory")
    else:
        stage=Path(tempfile.mkdtemp(prefix="release-",dir=runtime))/"payload"
        print(stage,flush=True)
        dependencies(stage)
        (stage.parent/"ready").touch()
    if not args.prepare:
        dist.mkdir(exist_ok=True)
        subprocess.run(["powershell.exe","-NoProfile","-File",root/"build-launcher.ps1"],cwd=root,check=True)
        compiler=Path(os.environ.get("JARVIS_ISCC",runtime/"bin/Inno/ISCC.exe"))
        subprocess.run([compiler,"/Q",f"/DStage={stage}",f"/DVersion={version}",root/"release.iss"],cwd=root,check=True)

