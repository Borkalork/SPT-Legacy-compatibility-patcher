from __future__ import annotations
import io,struct,collections
from pathlib import Path
from binary import *
# Known pointer remaps, from the previously tested Legends and Eco ports.
KNOWN={6014991791773097075:-7759032465914335435,3636676214322794896:8040300347869176104,8707602837007464315:5186746345875867476,-2073665628137660563:-1356647046583416465,-5858093835050610868:2597189213314417054,-3758734913177776308:-126979208041858503}
def full_names(blob):
 import UnityPy
 env=UnityPy.load(blob)
 result={}
 for o in env.objects:
  if o.type.name!='Shader':continue
  try:
   s=o.read();name=getattr(getattr(s,'m_ParsedForm',None),'m_Name',None) or s.m_Name
   if name:result[o.path_id]=name
  except Exception:pass
 return result
def cabpath(name):return 'archive:/'+name+'/'+name
def shader_catalog(blob):
 z=Bundle(blob);names=full_names(blob);cats={}
 for n,b in z.files():
  if n.endswith(('.resource','.resS')):continue
  a=Asset(b);catalog={}
  for pid in a.shaders():catalog[pid]=names.get(pid) or a.name(a.byid[pid])
  if catalog:cats[cabpath(n)]=catalog
 return cats
class Shaders:
 def __init__(self,target_path,custom_paths,log):
  cats=shader_catalog(Path(target_path).read_bytes())
  if len(cats)!=1:raise ValueError('select the base SPT 5.0 shaders bundle, not a custom shader library')
  self.path,self.ids=next(iter(cats.items()));self.by_name=collections.defaultdict(list)
  for pid,n in self.ids.items():
   if n:self.by_name[n].append(pid)
  if not all(x in self.ids for x in KNOWN.values()):raise ValueError('shader file does not match supported SPT 5.0 shader identities; no shader edits made')
  self.custom={}
  for p in custom_paths:
   try:
    self.custom.update(shader_catalog(p.read_bytes()))
    log('Indexed custom shaders: '+str(p.name))
   except Exception as e:log('REVIEW custom shader catalog '+p.name+': '+str(e))
  log(f'SPT shader catalog: {len(self.ids)} shaders, {len(self.custom)} custom libraries')
 def match(self,a,local_names,ref):
  fid,pid=ref
  if not pid:return None,None
  if fid<0 or fid>len(a.externals):return None,'invalid shader reference'
  src=a.externals[fid-1] if fid else 'local'
  if src==self.path:
   if pid in self.ids:return None,None
   if pid in KNOWN:return KNOWN[pid],None
   return None,f'unknown old base-game shader ID {pid}'
  if fid==0:
   if pid not in a.byid or a.byid[pid].cls!=48:return None,'local shader reference not a shader object'
   name=local_names.get(pid)
   if pid in KNOWN and name and self.ids.get(KNOWN[pid])==name:return KNOWN[pid],None
  elif src in self.custom:
   name=self.custom[src].get(pid)
  else:
   # Unknown external shader assets may be custom. Do not replace unsupported shaders.
   return None,f'unresolved external shader ID {pid} ({src})'
  if name and len(self.by_name.get(name,[]))==1:
   return self.by_name[name][0],None
  return None,f'no unique Unity 6 shader equivalent for {name or pid}'
def update_ab(a,edits,ptrmap,new_external):
 """Replace only exact typed preload PPtrs; append an explicit CAB dependency if necessary."""
 obs=[o for o in a.objects if o.cls==142]
 if len(obs)!=1:raise ValueError('expected one AssetBundle object')
 o=obs[0];data=bytearray(edits.get(o.pid,a.body(o)));f=io.BytesIO(data);astr(f);cnt=u32(f);seen=collections.Counter()
 for _ in bounds(cnt):
  off=f.tell();ptr=(i32(f),q64(f))
  if ptr in ptrmap:struct.pack_into('<iq',data,off,*ptrmap[ptr]);seen[ptr]+=1
 if new_external:
  for _ in bounds(u32(f)):astr(f);f.read(20)
  f.read(24);astr(f);off=f.tell();n=u32(f);names=[astr(f) for _ in bounds(n)];end=f.tell()
  dest=new_external.rsplit('/',1)[-1].lower()
  if dest not in [x.lower() for x in names]:
   struct.pack_into('<I',data,off,n+1);data[end:end]=sstr(dest)
 if data!=a.body(o):edits[o.pid]=bytes(data)
 return sum(seen.values())
def patch(a,zblob,engine,edits,notes):
 local_names={}
 if a.shaders():local_names=full_names(zblob)
 ptrmap={};changed=0;fid=a.externals.index(engine.path)+1 if engine.path in a.externals else len(a.externals)+1;new_external=None
 mats=list(a.mat_ptrs())
 from optic_materials import plan_base_repairs
 # Do not override a known remap or a supported current shader.
 fallback=plan_base_repairs(a,engine,mats)
 for o,name,pos,ref in mats:
  target,warning=engine.match(a,local_names,ref)
  if target is None and ref in fallback:
   target,role=fallback[ref]
   notes.append(f'OPTIC SCHEMA VERIFIED {name}: stale base-game shader {ref[1]} -> {role}')
   warning=None
  if warning:notes.append(f'REVIEW {name}: {warning}')
  if target is None:continue
  new=(fid,target)
  if ref==new:continue
  b=bytearray(a.body(o));struct.pack_into('<iq',b,pos,*new);edits[o.pid]=bytes(b);ptrmap[ref]=new;changed+=1
 if changed:
  if engine.path not in a.externals:new_external=engine.path
  preloads=update_ab(a,edits,ptrmap,new_external)
  notes.append(f'{changed} material references, {preloads} preload references remapped')
 return changed,new_external
