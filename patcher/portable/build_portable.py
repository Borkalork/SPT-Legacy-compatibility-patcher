"""Pack a prepared Windows Python tree and the patcher, then build with Go.
Usage: python portable/build_portable.py <prepared-python-dir> <go-bin> <output-exe>
The runtime must include Windows x64 CPython 3.12, Tk, and requirements.txt wheels.
The FMOD DLL must NOT be redistributed; portable_support verifies/reuses/downloads it.
"""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile
HERE=Path(__file__).resolve().parent
APP=HERE.parent
def main():
    runtime,go,output=map(lambda s:Path(s).resolve(),sys.argv[1:4])
    for f in ("python.exe","pythonw.exe","python312.dll","DLLs/_tkinter.pyd","tcl/tcl8.6/init.tcl","Lib/site-packages/UnityPy/__init__.py"):
        if not (runtime/f).is_file():raise ValueError("Missing runtime component: "+f)
    with tempfile.TemporaryDirectory(prefix="spt-v44-build-") as t:
        t=Path(t);manifest={};names=set()
        payload=t/"payload.zip"
        def add(z,p,name):
            if not p.is_file() or p.is_symlink() or "__pycache__" in p.parts or p.suffix==".pyc":return
            if p.name.lower()=="fmod.dll":return
            if name.casefold() in names:raise ValueError("Case-insensitive collision: "+name)
            names.add(name.casefold())
            data=p.read_bytes();manifest[name]={"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
            z.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        with zipfile.ZipFile(payload,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(runtime.rglob("*")):
                rel=p.relative_to(runtime)
                if rel.parts and rel.parts[0]=="Scripts":continue
                add(z,p,"python/"+rel.as_posix())
            for p in sorted(APP.rglob("*")):
                rel=p.relative_to(APP)
                if rel.parts[0] in ("tests","portable","__pycache__"):continue
                add(z,p,"app/"+rel.as_posix())
        (t/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,separators=(",",":")),encoding="utf-8")
        for n in ("bundle.go","main_windows.go","bundle_test.go"):shutil.copy2(HERE/n,t/n)
        env=dict(os.environ,GO111MODULE="off",CGO_ENABLED="0")
        subprocess.run([str(go),"test","bundle.go","bundle_test.go"],cwd=t,env=env,check=True)
        env.update(GOOS="windows",GOARCH="amd64")
        subprocess.run([str(go),"build","-trimpath","-ldflags=-H=windowsgui -s -w","-o",str(output),"bundle.go","main_windows.go"],cwd=t,env=env,check=True)
        # Keep a local packaging verification copy outside the release source.
        check=output.parent/"v44-build"/"verified-payload"
        check.mkdir(parents=True,exist_ok=True)
        shutil.copy2(payload,check/"payload.zip");shutil.copy2(t/"manifest.json",check/"manifest.json")
        print(f"Packed {len(manifest)} files; output {output}, {output.stat().st_size} bytes.")
if __name__=="__main__":main()
