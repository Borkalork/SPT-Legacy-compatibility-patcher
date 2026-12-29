"""Conservative, in-place-size .NET metadata port. No arbitrary IL or client DLL rewrites; narrowly verified CAG initializer edit."""
from __future__ import annotations
import struct,re,hashlib,collections
from pathlib import Path
import dnfile
from server_bundle import read_assemblies
from dncil.cil.body.reader import read_method_body_from_bytes
TARGETS={'SPTarkov.Server.Core':(5,0,0,0),'SPTarkov.Common':(5,0,0,0),'SPTarkov.DI':(5,0,0,0),'SPTarkov.Reflection':(5,0,0,0),'WTT-ServerCommonLib':(4,0,0,0)}
# TARGETS defines supported major/minor families and names, not a fixed
# AssemblyVersion. SPT 5.0.1 uses 5.0.1.0 in all four server DLLs.
def supported_target_version(name,v):
 return name in TARGETS and len(v)==4 and tuple(v[:2])==TARGETS[name][:2]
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
def target_version(name,targets,common=None):
 if name in targets:
  v=version(rows(targets[name],'Assembly')[0])
 elif common is not None and name.startswith('SPTarkov.'):
  rr=next((r for r in rows(common,'AssemblyRef') if str(r.Name)==name),None)
  if rr is None:raise ValueError('no verified local target '+name)
  v=version(rr)
 else:raise ValueError('target dependency DLL not found: '+name)
 if not supported_target_version(name,v):raise ValueError(f'{name} unsupported target version {v}; expected {TARGETS[name][0]}.{TARGETS[name][1]}.x')
 return v
def api_check(src,ref,targets,common):
 name=str(ref.Name);want=target_version(name,targets,common);st,sm=used_refs(src,name)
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
def metadata_type(pe,targets):
 # Old WTT assemblies declare a literal ModMetadata type. Other mods
 # (including mods with a uniquely named metadata record) can derive from
 # SPT's metadata base. Match its fully qualified identity in the *actual*
 # installed assembly, not merely a name or a property found in a random DLL.
 typedefs=rows(pe,'TypeDef')
 bases={'ModMetadata','AbstractModMetadata'}
 verified=set()
 for name,dst in targets.items():
  if name.startswith('SPTarkov.'):
   verified.update((name,fullname(t,dst)) for t in rows(dst,'TypeDef') if str(t.TypeName) in bases)
 def derives(t):
  seen=set()
  while id(t) not in seen:
   seen.add(id(t))
   parent=getattr(getattr(t,'Extends',None),'row',None)
   if isinstance(parent,dnfile.mdtable.TypeRefRow):
    return (scope(parent),fullname(parent)) in verified
   if not isinstance(parent,dnfile.mdtable.TypeDefRow):return False
   t=parent
  return False
 derived=[t for t in typedefs if derives(t) and not getattr(getattr(t,'Flags',None),'tdAbstract',False)]
 if len(derived)==1:return derived[0]
 if len(derived)>1:raise ValueError('multiple concrete SPT metadata types; cannot select safely: '+', '.join(fullname(t,pe) for t in derived[:10]))
 legacy=[t for t in typedefs if str(t.TypeName)=='ModMetadata']
 if len(legacy)==1:return legacy[0]
 candidates=[fullname(t,pe) for t in typedefs if 'metadata' in str(t.TypeName).lower()]
 msg='; candidate types: '+', '.join(candidates[:15]) if candidates else ''
 raise ValueError('no unique supported ModMetadata type or verified SPT metadata subclass'+msg)

def metadata_strings(pe,selected=None):
 # Map fields to the ldstr operands assigned by the selected metadata type's constructor or getter.
 res=collections.defaultdict(list)
 for t in rows(pe,'TypeDef'):
  if selected is not None:
   if t is not selected:continue
  elif str(t.TypeName)!='ModMetadata':continue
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
def semver(old,target):
 # Preserve original range operator and same-size metadata. A ranged 5.0.0
 # is valid across the 5.0 patch line; exact versions follow the installed patch.
 m=re.fullmatch(r'([~^]?)(\d+)\.(\d+)\.(\d+)',old)
 if not m:return None
 prefix=m.group(1)
 new=prefix+'.'.join(map(str,target[:3]))
 if len(new)==len(old):return new
 if prefix:
  new=prefix+f'{target[0]}.{target[1]}.0'
  if len(new)==len(old):return new
 return None
def remove_cag_backport(pe,out,selected,dep):
 # A narrowly scoped stack-neutral rewrite: remove the second Dictionary.Add
 # initializer, not the dependency dictionary, GUID string heap, or any API.
 from dependency_identity import BACKPORT,CAG,local_guid
 ids={BACKPORT,local_guid(BACKPORT)}
 fields=metadata_strings(pe,selected)
 if len(fields.get('ModGuid',[]))!=1 or fields['ModGuid'][0][1] not in (CAG,local_guid(CAG)):
  raise ValueError('native-only removal restricted to verified CAG')
 if len(dep)!=4 or dep[0][1]!='com.wtt.commonlib' or dep[2][1] not in ids or dep[3][1]!='^2.0.5':
  raise ValueError('unexpected CAG dependency initializer')
 hit=[]
 for m in selected.MethodList:
  if str(m.row.Name)!='.ctor' or not m.row.Rva:continue
  body=read_method_body_from_bytes(pe.get_data(m.row.Rva,65536))
  if body.exception_handlers:continue
  ins=body.instructions
  for k in range(len(ins)-15):
   seq=ins[k:k+16]
   if [i.opcode.name for i in seq]!=['newobj','dup','ldstr','ldstr','ldc.i4.0','newobj','callvirt','nop','dup','ldstr','ldstr','ldc.i4.0','newobj','callvirt','nop','stfld']:continue
   def token(i,table):
    v=i.operand.value
    if v>>24!=table:raise ValueError('unexpected CAG initializer token')
    return v&0xffffff
   def member(i):return rows(pe,'MemberRef')[token(i,10)-1]
   if [token(seq[i],0x70) for i in (2,3,9,10)]!=[v[0] for v in dep]:continue
   field=rows(pe,'Field')[token(seq[15],4)-1]
   if str(field.Name)!='<ModDependencies>k__BackingField' or not any(f.row is field for f in selected.FieldList):continue
   ctor,rng,add=member(seq[0]),member(seq[5]),member(seq[6])
   if member(seq[12]) is not rng or member(seq[13]) is not add:continue
   if not (str(ctor.Name)=='.ctor' and str(add.Name)=='Add' and ctor.Class.row is add.Class.row):continue
   typ=Sig(pe,add.Class.row.Signature.value).typ()
   if typ!=(21,(18,'System.Collections.Generic.Dictionary`2'),(14,(18,'SemanticVersioning.Range'))):continue
   if sig(pe,ctor)!=(32,0,1,()) or sig(pe,add)!=(32,0,1,((19,0),(19,1))):continue
   if str(rng.Name)!='.ctor' or fullname(rng.Class.row)!='SemanticVersioning.Range' or sig(pe,rng)!=(32,0,1,(14,2)):continue
   start,end=seq[8].offset,seq[15].offset
   branch=False
   for i in ins:
    if i.opcode.name.startswith(('br','beq','bge','bgt','ble','blt','bne','leave','switch')):
     dest=i.operand if isinstance(i.operand,list) else [i.operand]
     if any(isinstance(v,int) and start<=v<end for v in dest):branch=True
   if branch:continue
   pos=pe.get_offset_from_rva(m.row.Rva)
   hit.append((pos+start,pos+end))
 if len(hit)!=1:raise ValueError('CAG dependency initializer not uniquely verified; no local DLL modified')
 a,b=hit[0]
 out[a:b]=bytes(b-a)
 return {dep[2][0],dep[3][0]}

def convert_dll(path,targets,local_identity=True,*,expected_guid=None,strict_targets=False,source_data=None,dependency_aliases=None,remove_backport=False):
 data=Path(path).read_bytes() if source_data is None else source_data;pe=dnfile.dnPE(data=data)
 if pe.net is None:raise ValueError('native DLL not converted')
 # Only pure IL, unsigned server assemblies. Never modify BepInEx client plug-ins.
 if pe.net.struct.Flags!=1:raise ValueError('not a simple unsigned IL-only assembly')
 refs=[r for r in rows(pe,'AssemblyRef') if str(r.Name) in TARGETS]
 if not any(str(r.Name).startswith('SPTarkov.') for r in refs):raise ValueError('not an identifiable SPT server mod')
 selected=metadata_type(pe,targets)
 out=bytearray(data);notes=['Selected metadata type: '+fullname(selected,pe)];common=targets.get('WTT-ServerCommonLib');failures=[];resolved={}
 for r in refs:
  name=str(r.Name);old=version(r)
  try:
   if strict_targets and name not in targets:raise ValueError('actual installed target assembly required: '+name)
   new=target_version(name,targets,common);resolved[name]=new
   if not ((name.startswith('SPTarkov.') and old[0] in (4,5)) or (name=='WTT-ServerCommonLib' and old[0] in (3,4))):raise ValueError(f'unexpected source assembly reference: {name} {old}')
   # Check actual target APIs even if an earlier patcher already retargeted
   # the assembly. Only the unchanged CommonLib-only fallback stays as-is.
   if old!=new or name in targets or strict_targets:notes.append(api_check(pe,r,targets,common))
   if old==new:continue
   if r.struct.Flags&1:raise ValueError('strong-name ref cannot be rewritten')
   off=r.struct.get_file_offset()
   if bytes(out[off:off+8])!=struct.pack('<4H',*old):raise ValueError('assembly reference offset mismatch')
   out[off:off+8]=struct.pack('<4H',*new);notes.append(f'{name}: {old} → {new}')
  except Exception as e:failures.append(str(e))
 if failures:raise ValueError(' | '.join(failures))
 strings=metadata_strings(pe,selected)
 if expected_guid:
  guid=strings.get('ModGuid',[])
  if len(guid)!=1 or guid[0][1]!=expected_guid:raise ValueError('unexpected mod GUID; refusing specialized repair')
  if not any(str(r.Name)=='WTT-ServerCommonLib' for r in refs):raise ValueError('expected CommonLib assembly reference missing')
  if local_identity:raise ValueError('specialized repair must preserve the original mod GUID')
 spt=strings.get('SptVersion',[])
 if len(spt)!=1:raise ValueError('could not uniquely locate SPT metadata version string')
 # The actual Core version is the authoritative server release. If Core is
 # not a dependency, use another verified SPT target's installed version.
 spt_target=target_version('SPTarkov.Server.Core',targets,common) if ('SPTarkov.Server.Core' in targets or 'SPTarkov.Server.Core' in resolved) else next(v for n,v in resolved.items() if n.startswith('SPTarkov.'))
 index,old=spt[0];new=semver(old,spt_target);expected_spt=new
 if new is None or old.lstrip('~^')[0] not in ('4','5'):raise ValueError('unsupported SPT version expression '+old)
 if old!=new:us_patch(pe,out,index,old,new);notes.append('SptVersion '+old+' → '+new)
 dep=strings.get('ModDependencies',[])
 expected_dep=[]
 dropped=set()
 if remove_backport:
  if spt_target[:3]!=(5,0,1) or not all(n in targets for n in TARGETS):raise ValueError("CAG native-only mode requires actual SPT 5.0.1 and CommonLib assemblies")
  dropped=remove_cag_backport(pe,out,selected,dep)
  notes.append("Removed only CAG legacy Content Backport metadata entry; retained verified CommonLib dependency.")
 for i,(off,val) in enumerate(dep):
  if val.lower()=='com.wtt.commonlib':
   if i+1>=len(dep):raise ValueError('missing CommonLib dependency range')
   idx,old=dep[i+1];new=semver(old,target_version('WTT-ServerCommonLib',targets,common))
   if new is None or old.lstrip('~^')[0] not in ('3','4'):raise ValueError('unsupported CommonLib version expression '+old)
   expected_dep.append((idx,new))
   if old!=new:us_patch(pe,out,idx,old,new);notes.append('CommonLib dependency '+old+' → '+new)
 if expected_guid and len(expected_dep)!=1:raise ValueError('expected one exact CommonLib metadata dependency')
 # Only caller-verified local aliases are permitted. Keep the version range
 # unchanged and verify both old string and new metadata after writing.
 for old,new in (dependency_aliases or {}).items():
  if old.lower()=='com.wtt.commonlib' or not isinstance(new,str) or old==new:raise ValueError('invalid dependency alias')
  hits=[(off,val) for i,(off,val) in enumerate(dep) if i%2==0 and val==old]
  if len(hits)!=1:raise ValueError('ambiguous dependency alias '+old)
  off,val=hits[0];us_patch(pe,out,off,val,new);expected_dep.append((off,new))
  notes.append('Verified local dependency GUID '+old+' → '+new)

 # Content Backport is a dependency provider for CAG. Never introduce a
 # new alias on a later batch pass after a consumer was resolved to its
 # installed original GUID. Already-local identities are left unchanged.
 if local_identity and len(strings.get('ModGuid',[]))==1 and strings['ModGuid'][0][1]=='com.wtt.contentbackport':
  local_identity=False
  notes.append('Preserved original Content Backport GUID for dependent mods.')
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
  if str(r.Name) in TARGETS and version(r)!=resolved[str(r.Name)]:raise ValueError('reference verification failed')
 new_selected=metadata_type(new,targets)
 if fullname(new_selected,new)!=fullname(selected,pe):raise ValueError('metadata type verification failed')
 newstr=metadata_strings(new,new_selected)
 if newstr.get('SptVersion')!=[(spt[0][0],expected_spt)]:raise ValueError('SPT version verification failed')
 if expected_guid or not local_identity:
  if newstr.get('ModGuid')!=strings.get('ModGuid'):raise ValueError('mod GUID verification failed')
 expected_dependencies=[(off,dict(expected_dep).get(off,val)) for off,val in dep if off not in dropped]
 if newstr.get('ModDependencies',[])!=expected_dependencies:raise ValueError('mod dependency verification failed')
 return bytes(out),notes
def discover_targets(paths,log=lambda s:None):
 targets={}
 def accept(pe,source):
  if not pe.net:return False
  assemblies=rows(pe,'Assembly')
  if not assemblies:return False
  r=assemblies[0];name=str(r.Name)
  if name not in TARGETS:return False
  v=version(r)
  if not supported_target_version(name,v):log(f'Ignoring {source}: {name} version {v}, need {TARGETS[name][0]}.{TARGETS[name][1]}.x');return False
  if name not in targets:
   targets[name]=pe;log(f'Validated target metadata: {name} {v} from {source}')
  elif version(rows(targets[name],'Assembly')[0])!=v:
   log(f'REVIEW alternate {name} {v} at {source}; retaining first validated candidate {version(rows(targets[name],"Assembly")[0])}')
  return True
 for p in paths:
  p=Path(p)
  try:
   log('Inspecting server candidate: '+str(p))
   if p.suffix.lower()=='.exe':
    found=read_assemblies(p,{n.lower()+'.dll' for n in TARGETS})
    for n,b in found.items():accept(dnfile.dnPE(data=b),str(p)+' / '+n)
    if not found:
     log('No target DLLs in readable .NET single-file manifest: '+str(p))
     try:accept(dnfile.dnPE(str(p)),str(p))
     except Exception:pass
   else:accept(dnfile.dnPE(str(p)),str(p))
  except Exception as ex:log('Could not read target '+str(p)+': '+str(ex))
 return targets
