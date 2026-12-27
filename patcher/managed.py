"""Conservative, in-place-size .NET metadata port. No arbitrary IL or client DLL rewrites."""
from __future__ import annotations
import struct,re,hashlib,collections
from pathlib import Path
import dnfile
from server_bundle import read_assemblies
from dncil.cil.body.reader import read_method_body_from_bytes
TARGETS={'SPTarkov.Server.Core':(5,0,0,0),'SPTarkov.Common':(5,0,0,0),'SPTarkov.DI':(5,0,0,0),'SPTarkov.Reflection':(5,0,0,0),'WTT-ServerCommonLib':(4,0,0,0)}
def rows(pe,t):return getattr(pe.net.mdtables,t).rows if getattr(pe.net.mdtables,t,None) else []
def version(r):return tuple(getattr(r,f) for f in ['MajorVersion','MinorVersion','BuildNumber','RevisionNumber'])
def scope(r):
 if isinstance(r,dnfile.mdtable.TypeRefRow):
  s=r.ResolutionScope.row
  if isinstance(s,dnfile.mdtable.AssemblyRefRow):return str(s.Name)
  if isinstance(s,dnfile.mdtable.TypeRefRow):return scope(s)
 return None
def fullname(t,pe=None):
 if isinstance(t,dnfile.mdtable.TypeRefRow) and isinstance(t.ResolutionScope.row,dnfile.mdtable.TypeRefRow):return fullname(t.ResolutionScope.row,pe)+'+'+str(t.TypeName)
 if pe is not None and isinstance(t,dnfile.mdtable.TypeDefRow):
  nested=getattr(pe,'_wtt_nested_types',None)
  if nested is None:
   nested={id(n.NestedClass.row):n.EnclosingClass.row for n in rows(pe,'NestedClass')}
   pe._wtt_nested_types=nested
  if id(t) in nested:return fullname(nested[id(t)],pe)+'+'+str(t.TypeName)
 return '.'.join(s for s in [str(t.TypeNamespace),str(t.TypeName)] if s)
class Sig:
 def __init__(self,pe,b):self.pe=pe;self.b=bytes(b);self.pos=0
 def byte(self):
  if self.pos>=len(self.b):raise ValueError('signature truncated')
  x=self.b[self.pos];self.pos+=1;return x
 def num(self):
  a=self.byte()
  if a<128:return a
  if a<192:return ((a&63)<<8)|self.byte()
  if a<224:return ((a&31)<<24)|(self.byte()<<16)|(self.byte()<<8)|self.byte()
  raise ValueError('bad compressed integer')
 def tok(self):
  v=self.num();tag=v&3;rn=v>>2
  if tag>=3 or rn<=0:raise ValueError('unsupported type token')
  t=rows(self.pe,['TypeDef','TypeRef','TypeSpec'][tag])[rn-1]
  if tag==2:return Sig(self.pe,t.Signature.value).typ()
  return fullname(t,self.pe)
 def typ(self):
  v=self.byte()
  if v in (1,2,3,4,5,6,7,8,9,10,11,12,13,14,22,24,25,28):return v
  if v in (15,16,29,69):return (v,self.typ())
  if v in (17,18):return (v,self.tok())
  if v in (19,30):return (v,self.num())
  if v==21:
   t=self.typ();return (v,t,tuple(self.typ() for _ in range(self.num())))
  if v==20:
   t=self.typ();rank=self.num();sizes=tuple(self.num() for _ in range(self.num()));lo=tuple(self.num() for _ in range(self.num()));return (v,t,rank,sizes,lo)
  if v in (31,32):return(v,self.tok(),self.typ())
  if v==27:return(v,self.method())
  raise ValueError(f'unsupported signature type {v:#x}')
 def method(self):
  flags=self.byte()
  if flags==6:return ('field',self.typ())
  generic=self.num() if flags&16 else 0;cnt=self.num();ret=self.typ();params=[]
  for _ in range(cnt):
   if self.pos<len(self.b) and self.b[self.pos]==65:self.pos+=1;params.append('sentinel')
   params.append(self.typ())
  return(flags,generic,ret,tuple(params))
def sig(pe,r):
 s=Sig(pe,r.Signature.value);out=s.method()
 if s.pos!=len(s.b):raise ValueError('signature has trailing bytes')
 return out
def surface(pe):
 types=set();members=collections.defaultdict(set)
 for t in rows(pe,'TypeDef'):
  name=fullname(t,pe);types.add(name)
  for m in t.MethodList:
   try:members[name].add((str(m.row.Name),sig(pe,m.row)))
   except Exception:pass
  for m in t.FieldList:
   try:members[name].add((str(m.row.Name),sig(pe,m.row)))
   except Exception:pass
 return types,members
def used_refs(pe,assembly):
 types={fullname(t) for t in rows(pe,'TypeRef') if scope(t)==assembly}
 members=collections.defaultdict(set)
 for m in rows(pe,'MemberRef'):
  t=m.Class.row
  if isinstance(t,dnfile.mdtable.TypeRefRow) and scope(t)==assembly:members[fullname(t)].add((str(m.Name),sig(pe,m)))
 # Review generic TypeSpec members rooted in this assembly, rather than claiming all signatures checked.
 for m in rows(pe,'MemberRef'):
  t=m.Class.row
  if isinstance(t,dnfile.mdtable.TypeSpecRow):
   # Resolve the outer generic instantiation. If it belongs to the assembly, compare generic definition signatures.
   q=Sig(pe,t.Signature.value)
   try:
    if q.byte()!=21 or q.byte() not in (17,18):continue
    v=q.num();tag=v&3;rn=v>>2
    if tag!=1:continue
    tr=rows(pe,'TypeRef')[rn-1]
    if scope(tr)==assembly:members[fullname(tr)].add((str(m.Name),sig(pe,m)))
   except Exception:pass
 return types,members
def api_check(src,ref,targets,common):
 name=str(ref.Name);want=TARGETS[name];st,sm=used_refs(src,name)
 if name in targets:
  dst=targets[name];v=version(rows(dst,'Assembly')[0])
  if v!=want:raise ValueError(f'{name} target version {v}, expected {want}')
  dt,dm=surface(dst);evidence='actual target assembly'
 elif common is not None and name.startswith('SPTarkov.'):
  # CommonLib's own 5.0 references provide evidence where the SPT server is single-file.
  rr=next((r for r in rows(common,'AssemblyRef') if str(r.Name)==name),None)
  if rr is None or version(rr)!=want:raise ValueError(f'no verified local target {name} 5.0 reference')
  dt,dm=used_refs(common,name);evidence='CommonLib reference evidence only'
 else:raise ValueError('target dependency DLL not found: '+name)
 missingtypes=sorted(st-dt)
 missingmembers=[f'{t}.{m[0]}' for t,ms in sm.items() for m in ms if m not in dm.get(t,set())]
 if missingtypes or missingmembers:raise ValueError(f'{name}: {evidence}; {len(missingtypes)} missing/unverified types and {len(missingmembers)} missing/unverified members: '+', '.join(missingtypes+sorted(missingmembers)))
 return f'{name}: checked {len(st)} type and {sum(map(len,sm.values()))} member references ({evidence})'
def metadata_strings(pe):
 # Map fields to the ldstr operands assigned by ModMetadata's constructor or getter.
 res=collections.defaultdict(list)
 for t in rows(pe,'TypeDef'):
  if str(t.TypeName)!='ModMetadata':continue
  for method in t.MethodList:
   m=method.row;name=str(m.Name)
   if not m.Rva or not (name=='.ctor' or name.startswith('get_')):continue
   try:body=read_method_body_from_bytes(pe.get_data(m.Rva,65536))
   except Exception:continue
   pending=[]
   for i in body.instructions:
    v=getattr(i.operand,'value',None)
    if i.opcode.name=='ldstr':
     offset=v&0xffffff;us=pe.net.user_strings.get(offset)
     if us is not None:pending.append((offset,str(us)))
    elif i.opcode.name=='stfld' and isinstance(v,int) and v>>24==4:
     field=str(rows(pe,'Field')[(v&0xffffff)-1].Name)
     mm=re.match(r'<([^>]+)>k__BackingField',field)
     if mm and pending:res[mm[1]].extend(pending)
     pending=[]
   if name.startswith('get_') and pending:res[name[4:]].extend(pending)
 return {k:list(dict.fromkeys(v)) for k,v in res.items()}
def us_patch(pe,out,index,old,new):
 if len(old.encode('utf-16-le'))!=len(new.encode('utf-16-le')):raise ValueError('metadata string length change not supported')
 pos=pe.net.user_strings.file_offset+index;first=out[pos]
 sz=1 if first<128 else 2 if first<192 else 4
 pos+=sz;b=old.encode('utf-16-le')
 if out[pos:pos+len(b)]!=b:raise ValueError('user string offset mismatch')
 out[pos:pos+len(b)]=new.encode('utf-16-le')
def semver(old,major):
 m=re.fullmatch(r'([~^]?)(\d)\.(\d)\.(\d)',old)
 if not m:return None
 return m.group(1)+str(major)+'.0.0'
def convert_dll(path,targets,local_identity=True,*,expected_guid=None,strict_targets=False,source_data=None):
 data=Path(path).read_bytes() if source_data is None else source_data;pe=dnfile.dnPE(data=data)
 if pe.net is None:raise ValueError('native DLL not converted')
 # Only pure IL, unsigned server assemblies. Never modify BepInEx client plug-ins.
 if pe.net.struct.Flags!=1:raise ValueError('not a simple unsigned IL-only assembly')
 refs=[r for r in rows(pe,'AssemblyRef') if str(r.Name) in TARGETS]
 if not any(str(r.Name).startswith('SPTarkov.') for r in refs):raise ValueError('not an identifiable SPT server mod')
 if not any(str(t.TypeName)=='ModMetadata' for t in rows(pe,'TypeDef')):raise ValueError('no supported ModMetadata type')
 out=bytearray(data);notes=[];common=targets.get('WTT-ServerCommonLib');failures=[]
 for r in refs:
  name=str(r.Name);old=version(r);new=TARGETS[name]
  if strict_targets:
   if name not in targets:raise ValueError('actual installed target assembly required: '+name)
   try:notes.append(api_check(pe,r,targets,common))
   except Exception as e:failures.append(str(e));continue
  if old==new:continue
  if not ((name.startswith('SPTarkov.') and old[0]==4) or (name=='WTT-ServerCommonLib' and old[0]==3)):raise ValueError(f'unexpected source assembly reference: {name} {old}')
  if not strict_targets:
   try:notes.append(api_check(pe,r,targets,common))
   except Exception as e:failures.append(str(e));continue
  if r.struct.Flags&1:raise ValueError('strong-name ref cannot be rewritten')
  off=r.struct.get_file_offset();assert bytes(out[off:off+8])==struct.pack('<4H',*old)
  out[off:off+8]=struct.pack('<4H',*new);notes.append(f'{name}: {old} → {new}')
 if failures:raise ValueError(' | '.join(failures))
 strings=metadata_strings(pe)
 if expected_guid:
  guid=strings.get('ModGuid',[])
  if len(guid)!=1 or guid[0][1]!=expected_guid:raise ValueError('unexpected mod GUID; refusing specialized repair')
  if not any(str(r.Name)=='WTT-ServerCommonLib' for r in refs):raise ValueError('expected CommonLib assembly reference missing')
  if local_identity:raise ValueError('specialized repair must preserve the original mod GUID')
 spt=strings.get('SptVersion',[])
 if len(spt)!=1:raise ValueError('could not uniquely locate SPT metadata version string')
 index,old=spt[0];new=semver(old,5)
 if new is None or old.lstrip('~^')[0] not in ('4','5'):raise ValueError('unsupported SPT version expression '+old)
 if old!=new:us_patch(pe,out,index,old,new);notes.append('SptVersion '+old+' → '+new)
 dep=strings.get('ModDependencies',[])
 expected_dep=[]
 for i,(off,val) in enumerate(dep):
  if val.lower()=='com.wtt.commonlib':
   if i+1>=len(dep):raise ValueError('missing CommonLib dependency range')
   idx,old=dep[i+1];new=semver(old,4)
   if new is None or old.lstrip('~^')[0] not in ('3','4'):raise ValueError('unsupported CommonLib version expression '+old)
   expected_dep.append((idx,new))
   if old!=new:us_patch(pe,out,idx,old,new);notes.append('CommonLib dependency '+old+' → '+new)
 if expected_guid and len(expected_dep)!=1:raise ValueError('expected one exact CommonLib metadata dependency')
 if local_identity:
  guid=strings.get('ModGuid',[]);nm=strings.get('Name',[])
  if len(guid)!=1 or len(nm)!=1:raise ValueError('could not locate unique local GUID/name')
  idx,old=guid[0]
  if old.startswith('com.wtt.') and len(old)>10:
   new='local.'+hashlib.sha256(old.encode()).hexdigest()[:len(old)-6]
   us_patch(pe,out,idx,old,new);notes.append('Local TCF GUID '+old+' → '+new)
   idx,old=nm[0]
   if len(old)>=5:
    new=old[:-3]+' S5';us_patch(pe,out,idx,old,new);notes.append('Local TCF name '+old+' → '+new)
   notes.append('REVIEW mods depending on the old GUID must be updated manually')
  elif not old.startswith('local.'):notes.append('REVIEW non-WTT GUID left unchanged')
 # Validate assembly metadata and same-length substitutions with parser.
 new=dnfile.dnPE(data=bytes(out))
 if len(out)!=len(data) or len(rows(new,'MethodDef'))!=len(rows(pe,'MethodDef')):raise ValueError('DLL structural verification failed')
 for r in rows(new,'AssemblyRef'):
  if str(r.Name) in TARGETS and version(r)!=TARGETS[str(r.Name)]:raise ValueError('reference verification failed')
 newstr=metadata_strings(new)
 if newstr.get('SptVersion')!=[(spt[0][0],semver(spt[0][1],5))]:raise ValueError('SPT version verification failed')
 if expected_guid:
  if newstr.get('ModGuid')!=strings.get('ModGuid'):raise ValueError('mod GUID verification failed')
  actual=newstr.get('ModDependencies',[])
  matching=[actual[i+1] for i,(_,v) in enumerate(actual[:-1]) if v.lower()=='com.wtt.commonlib']
  if matching!=expected_dep:raise ValueError('CommonLib dependency verification failed')
 return bytes(out),notes
def discover_targets(paths,log=lambda s:None):
 targets={}
 def accept(pe,source):
  if not pe.net:return
  r=rows(pe,'Assembly')[0];name=str(r.Name)
  if name not in TARGETS:return
  v=version(r)
  if v!=TARGETS[name]:log(f'Ignoring {source}: {name} version {v}, need {TARGETS[name]}');return
  if name not in targets:
   targets[name]=pe;log(f'Validated target metadata: {name} {v} from {source}')
 for p in paths:
  p=Path(p)
  try:
   if p.suffix.lower()=='.exe':
    found=read_assemblies(p,{n.lower()+'.dll' for n in TARGETS})
    for n,b in found.items():accept(dnfile.dnPE(data=b),str(p)+' / '+n)
    if not found:
     try:accept(dnfile.dnPE(str(p)),str(p))
     except Exception:pass
   else:accept(dnfile.dnPE(str(p)),str(p))
  except Exception as ex:log('Could not read target '+str(p)+': '+str(ex))
 return targets
