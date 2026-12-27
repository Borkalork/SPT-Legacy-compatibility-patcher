"""Conservative legacy ADS controller compatibility.

In both supplied EVOLYS variants, animated-ADS parameters are declared but
never referenced by any serialized state, transition, selector or blend
tree. Identify only that exact dormant parameter group, preserving original
animations, defaults, controller size and all other object bytes.
No forced aiming or changes to weapon gameplay properties.
"""
from __future__ import annotations
import copy,io,struct,zlib
from binary import Asset,Bundle,align,astr,i32

# Trigger pair + the two animated-ADS floats; leave generic Aim_angle alone.
ALIASES={
 "AimingIn":("WttAimIn",9),
 "AimingOut":("WttAimOut",9),
 "IsAimingFloat":("WttAimFloat__",1),
 "PrevIsAimingFloatState":("WttPrevAimFloatState__",1),
}
# All four aliases have same byte length as original so layout stays intact.
def hashed(s):return zlib.crc32(s.encode("utf-8")) & 0xffffffff
def walk(v,path=()):
 if isinstance(v,dict):
  for k,x in v.items():yield from walk(x,path+(k,))
 elif isinstance(v,list):
  for i,x in enumerate(v):yield from walk(x,path+(i,))
 else:yield path,v

def parse(a,o,body=None):
 """Read the actual embedded controller type tree and capture leaf offsets.
 Reject unsupported layouts rather than guessing offsets or types."""
 nodes=a.trees[o.typeindex]
 if not nodes or len(nodes)>20000:raise ValueError("missing/oversized controller type tree")
 def tree(i):
  l,t,n,sz,m=nodes[i];children=[];j=i+1
  while j<len(nodes) and nodes[j][0]>l:
   child,j=tree(j);children.append(child)
  return (t,n,sz,m,children),j
 root,end=tree(0)
 if end!=len(nodes):raise ValueError("multiple controller tree roots")
 raw=a.body(o) if body is None else body
 f=io.BytesIO(raw);offsets={}
 def node(v,path):
  t,n,sz,m,children=v;start=f.tell()
  if t in ("#840","string"):
   val=astr(f);offsets[path]=(start+4,len(val.encode("utf-8")))
  elif t in ("#49","Array"):
   count=i32(f)
   if not 0<=count<=100000 or len(children)!=2:raise ValueError("invalid controller array layout")
   val=[node(children[1],path+(i,)) for i in range(count)]
  elif children:
   if len(children)==1 and children[0][0] in ("#49","Array"):val=node(children[0],path)
   elif len(children)==1 and children[0][1] in ("#106","data"):val=node(children[0],path)
   else:
    val={}
    for c in children:
     if c[1] in val:raise ValueError("duplicate field in controller tree")
     val[c[1]]=node(c,path+(c[1],))
  elif sz>=0:
   b=f.read(sz)
   if len(b)!=sz:raise ValueError("truncated controller")
   # Use raw integers for all primitives including float bit patterns:
   # this avoids float NaN comparisons and detects hash IDs anywhere.
   val=int.from_bytes(b,"little")
   offsets[path]=(start,sz)
  else:raise ValueError("unknown variable-width leaf "+t)
  if m&0x4000:align(f,4)
  if f.tell()>len(raw):raise ValueError("controller field exceeded extent")
  return val
 result=node(root,())
 if f.tell()!=len(raw):raise ValueError("controller size mismatch")
 return result,offsets

def edit_controller(a,o,restore=False):
 raw=a.body(o)
 # Fast rejection for the vast majority of ordinary controllers.
 mapping={alias:(orig,kind) for orig,(alias,kind) in ALIASES.items()} if restore else ALIASES
 if not all(name.encode() in raw for name in mapping):return None
 d,offsets=parse(a,o)
 values=d["m_Controller"]["m_Values"]["m_ValueArray"];tos=d["m_TOS"]
 keys=set()
 names=set()
 for row in tos:
  k=row["#155"];v=row["#778"]
  if k in keys or v in names:raise ValueError("ambiguous controller string table")
  keys.add(k);names.add(v)
 if "aimready" in " ".join(names).casefold():return None
 # Directly invoked aim states or other aim names can also be used by native
 # scripts even if not referenced by declared parameters. Preserve these.
 if any("aim" in n.casefold() and n not in {*mapping,"Aim_angle"} for n in names):return None
 locations={};expected=copy.deepcopy(d);new=bytearray(raw)
 for old,(alias,kind) in mapping.items():
  if len(old.encode())!=len(alias.encode()):raise ValueError("alias width changed")
  ident=hashed(old);replacement=hashed(alias)
  if replacement in keys or alias in names:return None
  ii=[i for i,v in enumerate(values) if v.get("m_ID")==ident]
  jj=[i for i,v in enumerate(tos) if v["#155"]==ident and v["#778"]==old]
  if len(ii)!=1 or len(jj)!=1:return None
  i,j=ii[0],jj[0]
  if values[i].get("#519")!=kind:return None
  vp=("m_Controller","m_Values","m_ValueArray",i,"m_ID")
  kp=("m_TOS",j,"#155");sp=("m_TOS",j,"#778")
  # Require exactly one declared parameter and one string table entry;
  # inspect the entire controller, including all transition and behaviour
  # vectors, for any other reference to the old identifier.
  if {p for p,v in walk(d) if isinstance(v,int) and v==ident}!={vp,kp}:return None
  if {p for p,v in walk(d) if isinstance(v,str) and v==old}!={sp}:return None
  locations[old]=(ident,alias,replacement,vp,kp,sp)
  keys.add(replacement);names.add(alias)
 # If the native behaviours are external or unresolved we cannot establish
 # dormancy. All state behaviour references in the two samples are local.
 for ptr in d.get("m_StateMachineBehaviours",[]):
  f,p=ptr["m_FileID"],ptr["m_PathID"]
  if p>=1<<63:p-=1<<64
  if p and (f!=0 or p not in a.byid):return None
 # Look for externalized behaviour references within every other object in
 # this serialized file, including static data and actual event payloads.
 # A false positive simply preserves the original.
 needles=[b"AimReady"]
 for old,(ident,alias,repl,*_) in locations.items():needles.extend((old.encode(),struct.pack("<I",ident),alias.encode(),struct.pack("<I",repl)))
 for other in a.objects:
  if other.pid==o.pid:continue
  b=a.body(other)
  if any(n in b for n in needles):return None
 for old,(ident,alias,replacement,vp,kp,sp) in locations.items():
  for path,before,after in ((vp,struct.pack("<I",ident),struct.pack("<I",replacement)),
                            (kp,struct.pack("<I",ident),struct.pack("<I",replacement)),
                            (sp,old.encode(),alias.encode())):
   start,size=offsets[path]
   if size!=len(before) or raw[start:start+size]!=before:raise ValueError("unexpected parameter byte layout")
   new[start:start+size]=after
  expected["m_Controller"]["m_Values"]["m_ValueArray"][vp[-2]]["m_ID"]=replacement
  expected["m_TOS"][kp[-2]]={"#155":replacement,"#778":alias}
 # Re-parse every field. Verify precisely the changes requested; defaults,
 # transitions, state names, cached references and clip pointers must match.
 checked,_=parse(a,o,bytes(new))
 if checked!=expected or len(new)!=len(raw):raise ValueError("ADS controller round-trip mismatch")
 return bytes(new)

def patch(blob,notes,scan=False,parsed=None):
 """Classify the exact dormant pattern. Restore verified V16 aliases only.
 Returns (possibly restored bundle, restored controller count, evidence).
 Original group bytes are unchanged in the ordinary V17 path.
 """
 z=parsed if parsed is not None else Bundle(blob)
 if not z.revision.startswith(("2019.4.","2022.3.")):return blob,0,False
 files=[(name,b) for name,b in z.files() if not name.endswith((".resource",".resS"))]
 if len(files)!=1:return blob,0,False
 name,b=files[0];a=Asset(b)
 if a.version not in (21,22):return blob,0,False
 controllers=[o for o in a.objects if o.cls==91]
 # One controller is required for a direct association with a weapon prefab.
 if len(controllers)!=1:return blob,0,False
 o=controllers[0]
 try:
  restored=edit_controller(a,o,restore=True)
  if restored is not None:
   notes.append(("AVAILABLE" if scan else "REPAIRED")+" ADS CONTROLLER: restored verified former V16 parameter aliases to original names; procedural-ADS template correction eligible.")
   return (blob if scan else z.rebuild({name:a.rebuild({o.pid:restored})})),1,True
  if edit_controller(a,o) is not None:
   notes.append("CHECKED ADS CONTROLLER: verified dormant animated-ADS declarations; original controller preserved; procedural-ADS template correction eligible.")
   return blob,0,True
 except (ValueError,KeyError,TypeError,IndexError,struct.error,RecursionError) as e:
  notes.append("REVIEW ADS controller "+str(o.pid)+": "+str(e))
 return blob,0,False
