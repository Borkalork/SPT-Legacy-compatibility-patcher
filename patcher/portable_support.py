"""Portable setup: resolve the upstream decoder without redistributing FMOD."""
from __future__ import annotations
import hashlib,io,os,zipfile,urllib.request
from pathlib import Path
import tempfile

WHEEL_URL="https://files.pythonhosted.org/packages/d2/3d/0bc89ec60114514bae299c589ebece9b46361e6f6b64d521f905a029b855/fmod_toolkit-0.1.3-cp38-abi3.abi3t-win_amd64.whl"
WHEEL_SHA="a56432c291d0cfbf9e88dcb94e144bc9f244672590871398f8e1891d5d6f3c2e"
DLL_SHA="0df48f4d0be671645776cec1d1531895135b090425201ec958b2eeccceb943e2"
DLL_ENTRY="fmod_toolkit/libfmod/Windows/x64/fmod.dll"
MAX_WHEEL=4*1024*1024

def digest(data):return hashlib.sha256(data).hexdigest()
def verified(p):
    try:return p.is_file() and p.stat().st_size<MAX_WHEEL and digest(p.read_bytes())==DLL_SHA
    except OSError:return False

def extract_decoder(wheel):
    if len(wheel)>MAX_WHEEL or digest(wheel)!=WHEEL_SHA:raise ValueError("Upstream FMOD toolkit wheel checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(wheel)) as z:
        entry=z.getinfo(DLL_ENTRY)
        if entry.file_size>MAX_WHEEL:raise ValueError("Unexpected decoder size")
        data=z.read(entry)
    if digest(data)!=DLL_SHA:raise ValueError("Decoder checksum mismatch")
    return data

def ensure_decoder(root,ask,fetch=None):
    root=Path(root)
    dest=root/"portable-dependencies"/"fmod-toolkit-0.1.3"/"fmod.dll"
    existing=root/"venv-312"/"Lib"/"site-packages"/Path(DLL_ENTRY)
    for p in (dest,existing):
        if verified(p):
            os.environ["PYFMODEX_DLL_PATH"]=str(p);return p
    if not ask():raise RuntimeError("The upstream FMOD decoder is needed by UnityPy. No mods were changed. Reopen the patcher when ready.")
    if fetch is None:
        def fetch():
            with urllib.request.urlopen(WHEEL_URL,timeout=30) as response:
                return response.read(MAX_WHEEL+1)
    data=extract_decoder(fetch())
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:
        tmp=Path(f.name);f.write(data)
    try:os.replace(tmp,dest)
    finally:
        if tmp.exists():tmp.unlink()
    if not verified(dest):raise ValueError("Decoder verification failed")
    os.environ["PYFMODEX_DLL_PATH"]=str(dest)
    return dest

def configure_portable(root):
    if os.environ.get("SPT_PATCHER_PORTABLE")!="1" or os.name!="nt":return
    from tkinter import messagebox
    base=Path(os.environ["LOCALAPPDATA"])/"SPT-WTT-Patcher"
    ensure_decoder(base,lambda:messagebox.askyesno(
        "First launch: upstream audio decoder",
        "Python and the other repair libraries are already included. The upstream FMOD decoder used by UnityPy is not redistributed in this executable. "
        "May the patcher download the pinned 0.1.3 toolkit wheel from PyPI and verify its SHA-256? No mod files are uploaded. This is a one-time step.",parent=root))
    from runtime_preview import dotnet10
    if not dotnet10()[0]:
        if messagebox.askyesno("Optional .NET 10 SDK","The preview/ADS plugin is compiled against your local game assemblies. "
            "The .NET 10 SDK is required for this stage. Other repair stages can still run. Open Microsoft's SDK download page?",parent=root):
            import webbrowser
            webbrowser.open("https://dotnet.microsoft.com/download/dotnet/10.0")
