"""Read selected managed assembly dependencies from a local .NET single-file EXE.
The server file is opened read-only, never executed or extracted to disk.
Format reference: dotnet/runtime Microsoft.NET.HostModel/Bundle/{Bundler,Manifest,FileEntry}.cs
"""
from pathlib import Path
import mmap, struct, zlib, os

MARKER=bytes.fromhex('8b1202b96a612038727b930214d7a03213f5b9e6efae3318ee3b2dce24b36aae')
MAX_ASSEMBLY=256*1024*1024

def unpack(f,fmt):
 size=struct.calcsize(fmt);data=f.read(size)
 if len(data)!=size:raise ValueError('truncated .NET bundle manifest')
 return struct.unpack(fmt,data)

def string(f):
 n=0
 for i in range(5):
  b,=unpack(f,'<B');n|=(b&127)<<(i*7)
  if b<128:break
 else:raise ValueError('invalid .NET bundle string length')
 if n>32768:raise ValueError('oversized .NET bundle string')
 data=f.read(n)
 if len(data)!=n:raise ValueError('truncated .NET bundle string')
 return data.decode('utf-8')

def read_assemblies(path,wanted):
 """Return only wanted DLL bytes from a supported bundle manifest."""
 with Path(path).open('rb') as source:
  with mmap.mmap(source.fileno(),0,access=mmap.ACCESS_READ) as f:
   # The bundle marker is normally in the apphost, but large/relocated hosts
   # and incidental signature bytes need not put the first valid marker in
   # the first 8 MiB. Check full mapped file and validate candidate offsets.
   start=8;headers=set();invalid=False
   while True:
    pos=f.find(MARKER,start)
    if pos<0:break
    start=pos+len(MARKER)
    header,=struct.unpack_from('<Q',f,pos-8)
    if not header:continue
    if not pos+len(MARKER)<=header<len(f)-12:
     invalid=True;continue
    major,minor,count=struct.unpack_from('<IIi',f,header)
    if major not in (1,2,6) or minor!=0 or not 0<=count<=100000:
     invalid=True;continue
    headers.add(header)
    if len(headers)>1:raise ValueError('ambiguous .NET bundle manifests')
   if not headers:
    if invalid:raise ValueError('invalid or unsupported .NET bundle header')
    return {}
   header=next(iter(headers))
   f.seek(header);major,minor,count=unpack(f,'<IIi')
   if major not in (1,2,6) or minor!=0 or not 0<=count<=100000:raise ValueError('unsupported .NET bundle manifest version or count')
   string(f)
   if major>=2:unpack(f,'<QQQQQ')
   entries={}
   for _ in range(count):
    off,size=unpack(f,'<qq');compressed=unpack(f,'<q')[0] if major>=6 else 0
    typ,=unpack(f,'<B');name=string(f).replace('\\','/').rsplit('/',1)[-1]
    if typ!=1 or name.lower() not in wanted:continue
    if name.lower() in entries:raise ValueError('duplicate target DLL in .NET bundle')
    if not (0<size<=MAX_ASSEMBLY and 0<=compressed<=MAX_ASSEMBLY and 0<=off and off+(compressed or size)<=header):raise ValueError('invalid embedded assembly extent')
    entries[name.lower()]=(off,size,compressed)
   results={}
   for name,(off,size,compressed) in entries.items():
    raw=f[off:off+(compressed or size)]
    if compressed:
     d=zlib.decompressobj(-15);raw=d.decompress(raw,size+1)
     if not d.eof or d.unconsumed_tail or d.unused_data:raise ValueError('invalid compressed assembly stream')
    if len(raw)!=size or not raw.startswith(b'MZ'):raise ValueError('invalid embedded managed assembly')
    results[name]=raw
   return results

# Windows Explorer displays SPT.Server.lnk as "SPT.Server". Read the shortcut
# metadata without launching it (or its arguments), then inspect the actual
# target file/directory. No game files, registry or installed shortcuts edited.
from functools import lru_cache
import subprocess, json, re

def linked(p):
 return p.is_symlink() or getattr(p,"is_junction",lambda:False)()

@lru_cache(maxsize=64)
def _windows_shortcut(path,size,mtime):
 if os.name!="nt":raise ValueError("Windows shortcut resolution requires Windows")
 env=os.environ.copy();env["SPT_PATCHER_LINK"]=path
 command="$ErrorActionPreference='Stop'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SPT_PATCHER_LINK); [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); [pscustomobject]@{target=$s.TargetPath;arguments=$s.Arguments;working=$s.WorkingDirectory}|ConvertTo-Json -Compress"
 # Use a fixed local PowerShell command and pass the path as data, not code.
 # CreateShortcut here reads existing metadata; it does not run or save it.
 exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
 if not exe.is_file():raise ValueError("Windows PowerShell not found; select actual server EXE or DLL")
 proc=subprocess.run([str(exe),"-NoLogo","-NoProfile","-NonInteractive","-Command",command],env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=15,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
 if proc.returncode:raise ValueError("could not read Windows shortcut metadata: "+proc.stderr.strip()[:200])
 return json.loads(proc.stdout)

def shortcut_paths(path,log):
 p=Path(path)
 st=p.stat();data=_windows_shortcut(str(p),st.st_size,st.st_mtime_ns)
 target=data.get("target","");working=data.get("working","")
 args=data.get("arguments","")
 base=Path(os.path.expandvars(working)) if working else p.parent
 if not base.is_absolute():base=p.parent/base
 def filepath(value):
  value=os.path.expandvars(value.strip('"'))
  q=Path(value)
  return q if q.is_absolute() else base/q
 # Arguments are never executed. Recognize only existing direct server EXE/DLL
 # file arguments, including dotnet.exe "<server DLL>" and cmd wrappers.
 candidates=[]
 for val in [target,*[a or b for a,b in re.findall(r'"([^"]+)"|([^\s"]+)',args)]]:
  if not val:continue
  q=filepath(val)
  if not q.is_file() or linked(q) or q.suffix.casefold() not in (".exe",".dll"):continue
  n=q.name.casefold()
  if n in ("dotnet.exe","cmd.exe","powershell.exe","pwsh.exe","explorer.exe","wscript.exe","cscript.exe"):continue
  if q!=filepath(target) and not any(x in n for x in ("spt","server","tushonka","aki")):continue
  if q not in candidates:candidates.append(q)
 log(f"Resolved server shortcut: {p} -> {target or '(empty target)'}")
 if candidates:
  for q in candidates:log("Shortcut server candidate: "+str(q))
 else:log("REVIEW shortcut target is not itself a readable server EXE/DLL; use Advanced settings to select the server directory.")
 # Working directory is meaningful only if near the shortcut or one of the
 # identified server targets, and never scan Windows/system/drive roots.
 dirs=[]
 if target:
  wrapper=filepath(target)
  if wrapper.is_file() and not linked(wrapper) and wrapper.suffix.casefold() in (".cmd",".bat",".ps1") and wrapper.resolve().is_relative_to(p.parent.resolve()):
   dirs.append(wrapper.parent.resolve())
   log("Server shortcut uses a script wrapper; inspecting its directory without executing it: "+str(wrapper))
 if base.is_dir() and not linked(base) and base!=Path(base.anchor):
  base=base.resolve()
  if base.is_relative_to(p.parent.resolve()) or any(q.resolve().is_relative_to(base) for q in candidates):dirs.append(base)
 return candidates,dirs

def candidate_paths(mod,shader,common,explicit,names,log=lambda s:None):
 """Find the real server in split/flat installs, including Windows shortcuts.

 A user-selected outside directory is isolated; automatically discovered roots
 remain bounded to the chosen installation (plus the server shortcut target).
 """
 wanted={n.casefold()+'.dll' for n in names}
 roots=[];seen=set();files=[]
 def addroot(p,depth):
  p=Path(p)
  if p.is_dir() and not linked(p) and p.resolve()!=Path(p.resolve().anchor):
   k=p.resolve()
   if (k,depth) not in roots:roots.append((k,depth))
 def addfile(p):
  p=Path(p)
  if p.is_file() and not linked(p):
   p=p.resolve()
   if p not in files:files.append(p)
 def serverlike(n):
  n=n.casefold()
  return n.endswith(".exe") and any(x in n for x in ("spt","server","tushonka","aki")) and not any(x in n for x in ("launcher","installer","patcher","updater","unins"))
 def shortcutlike(n):
  n=n.casefold()
  return n.endswith(".lnk") and ("server" in n or "tushonka" in n) and not any(x in n for x in ("launcher","installer","updater"))
 def addshortcut(p):
  try:
   discovered,dirs=shortcut_paths(p,log)
   for q in discovered:
    addfile(q);addroot(q.parent,4)
   for q in dirs:addroot(q,3)
  except (OSError,ValueError,subprocess.SubprocessError,json.JSONDecodeError) as e:log(f"REVIEW could not resolve shortcut {p}: {e}")
 # Infer only from the chosen installation's mods folder and shader path.
 runtimes=[]
 for val in (mod,):
  if not val:continue
  for q in (Path(val),*Path(val).parents):
   if q.name.casefold()=="spt_runtime":runtimes.append(q);break
   if q.name.casefold()=="mods" and q.parent.name.casefold()=="user":
    runtimes.append(q.parent.parent);break
 if shader:
  q=Path(shader)
  if len(q.parents)>3:
   game=q.parents[3]
   if (game/"SPT_Runtime").is_dir():runtimes.append(game/"SPT_Runtime")
   elif (game/"user/mods").is_dir():runtimes.append(game)
 # Only fall back to the CommonLib location if neither the mod nor game
 # identified its own runtime, avoiding accidental cross-install assembly mixing.
 if not runtimes and common:
  for q in Path(common).parents:
   if q.name.casefold()=="spt_runtime":runtimes.append(q);break
   if q.name.casefold()=="mods" and q.parent.name.casefold()=="user":
    runtimes.append(q.parent.parent);break
 installs=list(dict.fromkeys(q.resolve() for q in runtimes if q.is_dir()))
 bases=list(dict.fromkeys(q.parent if q.name.casefold()=="spt_runtime" else q for q in installs))
 p=Path(explicit).expanduser() if explicit else None
 # The old Advanced UI saved the runtime directory as an explicit override.
 # Treat a path inside this installation as an additional hint, not a reason
 # to ignore the game root and its SPT.Server shortcut.
 local=p is None or any(p.resolve().is_relative_to(b) for b in bases)
 if p is not None and not p.exists():
  if not installs:raise ValueError("selected SPT server path was not found")
  log("REVIEW saved server path not found; checking detected installation instead: "+str(p))
  p=None;local=True
 if p is not None:
  if p.is_file():
   if p.suffix.casefold()==".lnk":addshortcut(p)
   elif p.suffix.casefold() in (".exe",".dll"):addfile(p);addroot(p.parent,0 if not local else 4)
   else:raise ValueError("selected server file is not an EXE, DLL or Windows shortcut")
  elif p.is_dir():addroot(p,5)
  else:raise ValueError("selected SPT server path is not a regular path")
 if local:
  for rt in installs:addroot(rt,5)
  for base in bases:
   # Direct game-root files and known server directories, not arbitrary
   # game asset trees, unrelated programs, profile data, or other installs.
   addroot(base,0)
   try:
    for d in base.iterdir():
     n=d.name.casefold()
     if d.is_dir() and not linked(d) and n not in ("spt_runtime","bepinex","user","mods") and (("server" in n or "tushonka" in n) or n in ("spt","aki","bin","runtime","publish")):
      addroot(d,5)
   except OSError:pass
 excluded={"user","mods","profiles","bepinex","logs","cache","temp","backups","escapeFromTarkov_Data".casefold(),"streamingassets","spt-patcher-work","spt-patcher-backups","screenshots","database","db","node_modules"}
 idx=0
 # Shortcut resolution can append the actual target's directory for inspection.
 while idx<len(roots):
  root,limit=roots[idx];idx+=1
  scan=(root,limit)
  if scan in seen:continue
  seen.add(scan);log("Searching server assemblies in "+str(root))
  for parent,dirs,fnames in os.walk(root,followlinks=False):
   here=Path(parent);depth=len(here.relative_to(root).parts)
   dirs[:]=sorted(d for d in dirs if depth<limit and d.casefold() not in excluded and not linked(here/d))
   for n in sorted(fnames,key=str.casefold):
    q=here/n;low=n.casefold()
    if not q.is_file() or linked(q):continue
    if low in wanted or serverlike(low):addfile(q)
    elif depth==0 and shortcutlike(low):addshortcut(q)
 log(f"Server discovery: {len(files)} candidate file(s).")
 return files
