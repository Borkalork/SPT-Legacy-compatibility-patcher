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
   pos=f.find(MARKER,8,min(len(f),8*1024*1024))
   if pos<8:return {}
   header,=struct.unpack_from('<Q',f,pos-8)
   if not header:return {}
   if not pos+len(MARKER)<=header<len(f)-12:raise ValueError('invalid .NET bundle header offset')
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

def candidate_paths(mod,shader,common,explicit,names):
 """Search only nearby SPT Runtime folders / a user-selected server path."""
 mod=Path(mod);roots=[]
 if explicit:
  p=Path(explicit)
  if p.is_file():return [p]
  if p.is_dir():roots.append(p)
  else:raise ValueError('selected SPT server path was not found')
 else:
  for p in mod.parents:
   if p.name.lower()=='spt_runtime':roots.append(p);break
  if shader:
   p=Path(shader)
   if len(p.parents)>3:roots.append(p.parents[3]/'SPT_Runtime')
  if common:
   for p in Path(common).parents:
    if p.name.lower()=='spt_runtime':roots.append(p);break
 seen=set();files=[];wanted={n.lower()+'.dll' for n in names}
 for root in roots:
  if not root.is_dir():continue
  root=root.resolve()
  if root in seen or root==Path(root.anchor):continue
  seen.add(root)
  for parent,dirs,fnames in os.walk(root,followlinks=False):
   p=Path(parent);depth=len(p.relative_to(root).parts)
   dirs[:]=[d for d in dirs if depth<3 and d.lower() not in ('user','mods','profiles','bepinex','logs','cache','temp','backups') and not (p/d).is_symlink()]
   for n in fnames:
    low=n.lower()
    if low in wanted or (low.endswith('.exe') and ('spt' in low or 'server' in low) and not any(x in low for x in ('launcher','installer','patcher','updater'))):
     file=p/n
     if not file.is_symlink() and file.is_file() and file not in files:files.append(file)
 return sorted(files,key=lambda p:(p.suffix.lower()!='.dll',str(p).lower()))
