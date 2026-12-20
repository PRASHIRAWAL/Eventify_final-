"""Build a deterministic internal source archive from the committed allowlist."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
TOP={"AUTHORS.md","CHANGELOG.md","CONTRIBUTIONS.md","COPYRIGHT.md","LICENSE","README.md",
     "THIRD_PARTY_NOTICES.md","requirements.txt","requirements-lock.txt","scripts/release.py"}
DOCS={"architecture.md","api.md","algorithms.md","deployment.md","features_v4.md","security.md",
      "testing.md","update_v4.md","scheduling_v4.md","openapi.json","permissions.md","database.md"}


def allowed(path):
    parts=Path(path).parts
    if any(p.startswith(".") or p=="__pycache__" for p in parts):
        return False
    if path in TOP or path=="Frontend/fonts/LICENSE":
        return True
    if len(parts)==2 and parts[0]=="doc":
        return parts[1] in DOCS
    if len(parts)==2 and parts[0]=="notices":
        return path.endswith(".txt")
    if parts[0]=="Frontend":
        return (len(parts)==2 and path.endswith((".html",".js",".css")) and parts[1]!="teaminfo.css") or (
                path.startswith("Frontend/fonts/poppins-latin-") and path.endswith(".woff2"))
    return path.endswith(".py") and (len(parts)==2 and parts[0] in ("backend","tests")
            or len(parts)==3 and parts[0]=="backend" and parts[1] in ("services","engines"))


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build():
    commit=git("rev-parse","HEAD").decode().strip()
    paths=sorted(p for p in git("ls-tree","-r","--name-only",commit).decode().splitlines() if allowed(p))
    if not TOP.issubset(paths) or not all("doc/"+p in paths for p in DOCS):
        raise RuntimeError("Release documentation missing")
    if git("diff","--name-only",commit,"--",*paths):
        raise RuntimeError("Commit release changes before building")
    files={p:git("show",commit+":"+p) for p in paths}
    manifest=dict(product="Eventify++ V4",schema=9,commit=commit,distribution="Internal review only",
                  tests=files["doc/testing.md"].decode(),dependencies=files["requirements-lock.txt"].decode().splitlines(),
                  sha256={p:digest(data) for p,data in files.items()})
    files["manifest.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    directory=ROOT/"generated"/"releases"/commit[:12]
    directory.mkdir(parents=True,exist_ok=True)
    archive=directory/"Eventify-V4-source.zip"
    with zipfile.ZipFile(archive,"w") as bundle:
        for path,data in files.items():
            info=zipfile.ZipInfo("Eventify-V4/"+path,date_time=(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            bundle.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() or len(bundle.namelist())!=len(files):
            raise RuntimeError("Archive verification failed")
        for path,h in manifest["sha256"].items():
            if digest(bundle.read("Eventify-V4/"+path))!=h:
                raise RuntimeError("Digest mismatch for "+path)
    (directory/"manifest.json").write_bytes(files["manifest.json"])
    checksum=digest(archive.read_bytes())
    (directory/"SHA256SUMS.txt").write_bytes((checksum+"  "+archive.name+"\n").encode())
    print(archive,checksum,len(paths))


if __name__=="__main__":
    build()
