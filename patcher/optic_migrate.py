"""Migrate verified legacy discrete optic component graphs to the local Unity 6 schema.
No stock bundle assets are distributed. Only local type metadata, default fields
and a verified local shader reference inform the edit. Unsupported layouts are unchanged.
"""
from __future__ import annotations
import io, math, struct
from pathlib import Path
from binary import Asset,Bundle,astr,sstr,i32,u32,q64,pad
from preview_schema import decode_stock_tree,script_metadata,script_reference

ELCAN='assets/content/items/mods/scopes/scope_all_elcan_specter_dr_1-4.bundle'
ACOG='assets/content/items/mods/scopes/scope_base_trijicon_acog_ta01nsn_4x32.bundle'
LEGACY_LENS=-9032217959805226132
LENS_SIGNATURE=('_FresAdd','_FresPow','_NormalHideness','_Shininess','_SpecPower','_SwitchToSightMultiplier','_ReflectColor','_SpecColor')
BASE_FIELDS=('#374','#349','#490','#427')
OLD_ROLES={'ScopeData','ScopeCameraData','ScopeEffectsData','OpticSight'}
def pointer(data,off):
 return struct.unpack_from('<iq',data,off)
def pp(pid,fid=0):return struct.pack('<iq',fid,pid)
def node_tree(tree):
 def read(i):
  l,ty,n,sz,flags=tree[i];children=[];j=i+1
  while j<len(tree) and tree[j][0]>l:
   child,j=read(j);children.append(child)
  return (ty,n,sz,flags,children),j
 if not tree:return None
 root,end=read(0)
 if end!=len(tree):raise ValueError('invalid type tree root')
 return root
def fields(tree,data):
 """Decode the actual type tree to bounded byte spans, respecting array counts
 and Unity alignment. Used only for comparison and lossless field transfer."""
 spans={}
 root=node_tree(tree)
 def walk(node,pos,path):
  ty,n,sz,flags,ch=node;start=pos
  if ty=='#49':
   if len(ch)!=2:raise ValueError('unknown array node')
   if pos+4>len(data):raise ValueError('truncated array')
   count=struct.unpack_from('<i',data,pos)[0]
   if not 0<=count<=10000:raise ValueError('oversized optic field array')
   pos+=4
   for i in range(count):pos=walk(ch[1],pos,path+(str(i),))
  elif ch:
   for c in ch:pos=walk(c,pos,path+(c[1],))
  else:
   if sz<0:raise ValueError('unknown variable leaf '+str(path))
   pos+=sz
  if flags&0x4000:pos=(pos+3)//4*4
  if pos>len(data):raise ValueError('optic field outside object: '+str(path))
  spans[path]=(start,pos)
  return pos
 end=walk(root,0,())
 if end!=len(data):raise ValueError('optic tree does not cover serialized object %d/%d'%(end,len(data)))
 return spans
def get(data,spans,*path):
 a,b=spans[tuple(path)];return data[a:b]
def put(dst,spans,path,value):
 a,b=spans[tuple(path)]
 if b-a!=len(value):raise ValueError('field size mismatch '+str(path))
 dst[a:b]=value
def field_pointer(data,spans,*path):
 x=get(data,spans,*path)
 if len(x)!=12:raise ValueError('invalid PPtr field')
 return pointer(x,0)
def tree_for(a,o):
 return a.trees[o.typeindex] if a.version in (21,22) else decode_stock_tree(a.type_records[o.typeindex][-1])[0]
def verified_role(a,o):
 s=script_reference(a,o)
 if s is None:return None
 ident,off,prop=script_metadata(a,s)
 return ident[1],s,ident,off,prop
def role_ref(a,o):
 r=verified_role(a,o)
 if not r:raise ValueError('missing local script')
 role,sc,ident,off,prop=r
 hp,_,_,th,raw=a.type_records[o.typeindex]
 tree,blob=decode_stock_tree(raw)
 data=a.body(o);spans=fields(tree,data)
 return dict(role=role,identity=ident,property_hash=prop,script_hash=a.b[hp-16:hp],type_hash=th,tree=tree,blob=blob,data=data,spans=spans)
def gather_stock(root,dependency=ELCAN):
 if not root:return None
 p=Path(root)/dependency
 if not p.is_file():return None
 z=Bundle(p.read_bytes())
 if not z.revision.startswith('6000.'):return None
 for cab,b in z.files():
  if cab.endswith(('.resource','.resS')):continue
  a=Asset(b)
  if a.version!=23 or not a.tree:continue
  refs={}
  for o in a.objects:
   if o.cls!=114:continue
   r=verified_role(a,o)
   if not r or r[0] not in ('OpticSettings','OpticSight'):continue
   ref=role_ref(a,o);sp=ref['spans'];d=ref['data']
   if r[0]=='OpticSettings':
    if any(get(d,sp,*k)[0] for k in [('_camera','_isAdjustableOptic'),('_nightVision','_isEnabled'),('_thermalVision','_isEnabled')]):continue
    if field_pointer(d,sp,'_aimModule','_mesh')!=(0,0) or field_pointer(d,sp,'_camera','_adjustable','_scopeZoomHandler')!=(0,0):continue
    # No borrowed references in prototype modules, including nested arrays.
    for key in sp:
     if key and key[-1]=='m_FileID' and key[0] not in BASE_FIELDS:
      par=key[:-1]
      if field_pointer(d,sp,*par)!=(0,0):raise ValueError('stock optic settings prototype owns an asset reference')
    if get(d,sp,'_aimModule')!=bytes(40):continue
   if r[0] not in refs:refs[r[0]]=ref
   elif any(ref[k]!=refs[r[0]][k] for k in ('identity','property_hash','script_hash','type_hash','tree','blob')):
    raise ValueError('stock optic role schema disagreement')
  if set(refs)!={'OpticSettings','OpticSight'}:continue
  lens=[]
  for o in a.objects:
   if o.cls!=48:continue
   if sstr('CW FX/OpticLens') in a.body(o):
    # The current local shader must actually be used by a stock glass material
    # with the same characteristic lens controls.
    mats=[n for m,n,_,ptr in a.mat_ptrs() if ptr==(0,o.pid) and all(sstr(k) in a.body(m) for k in LENS_SIGNATURE)]
    if len(mats)==1:lens.append(o.pid)
  if len(lens)!=1:raise ValueError('local stock OpticLens shader not verified')
  return dict(settings=refs['OpticSettings'],sight=refs['OpticSight'],
    shader=(f'archive:/{cab}/{cab}',lens[0]),dependency=dependency)
 return None

def local(a,p,classes):
 if p[0] or p[1] not in a.byid or a.byid[p[1]].cls not in classes:raise ValueError('unverified local optic reference '+str(p))
 return a.byid[p[1]]
def go_components(a,go):
 f=a.reader(go);count=u32(f)
 if count>10000:raise ValueError('invalid GameObject component list')
 out=[(i32(f),q64(f)) for _ in range(count)];return out,f.tell()
def go_name(a,go):
 _,off=go_components(a,go);f=a.reader(go);f.seek(off+4);return astr(f)
def script_body(a,sc,ref):
 _,off,_=script_metadata(a,sc)
 i=ref['identity']
 # MonoScript object name is part of the identity, not just its class name.
 f=a.reader(sc);astr(f);execution=f.read(4)
 return sstr(i[0])+execution+ref['property_hash']+b''.join(sstr(x) for x in i[1:])
def align_metadata(a,type_changes,deleted):
 """The object table retains all live IDs and original data offsets. Deleted
 component records are removed; their unreachable data is harmless padding."""
 oldend=a.headerlen+a.msize
 if oldend>a.dataoff or any(a.b[oldend:a.dataoff]):raise ValueError('unsupported metadata padding')
 meta=bytearray(a.b[:oldend]);first=(a.object_count_pos+4+3)//4*4
 rows=[]
 for pos,o in enumerate(a.objects):
  start=o.tablepos-8
  end=(a.objects[pos+1].tablepos-8) if pos+1<len(a.objects) else o.tablepos+(12 if a.version==21 else 16)
  if start<first or end<=start:raise ValueError('bad object table span')
  rows.append((o,start,end))
 if rows[0][1]!=first:raise ValueError('unexpected initial object offset')
 if deleted:
  meta[first:rows[-1][2]]=b''.join(a.b[start:end] for o,start,end in rows if o.pid not in deleted)
  struct.pack_into('<i',meta,a.object_count_pos,len(a.objects)-len(deleted))
 delta=0
 for ti,ref in sorted(type_changes.items(),reverse=True):
  hp,bp,end,_,_=a.type_records[ti]
  if bp!=hp+16 or a.types[ti]!=114:raise ValueError('unverified MonoBehaviour type record')
  repl=ref['script_hash']+ref['type_hash']+ref['blob']
  delta+=len(repl)-(end-(hp-16))
  meta[hp-16:end]=repl
 after=a.object_count_pos+4+delta;first+=delta
 if any(meta[after:first]):raise ValueError('unexpected object table alignment')
 meta[after:first]=bytes((-after)%4)
 msize=len(meta)-a.headerlen;meta=bytearray(pad(bytes(meta)));data=a.b[a.dataoff:]
 if a.version==21:struct.pack_into('>4I',meta,0,msize,len(meta)+len(data),a.version,len(meta))
 else:struct.pack_into('>IQQ',meta,20,msize,len(meta)+len(data),len(meta))
 return bytes(meta)+data

def bundle_body(a,o,removed,oldshader,newshader,dependency):
 """Remove obsolete components from preload list, preserving each container's
 preload ranges and replacing the exact old shader pointer. Add local dependency."""
 data=a.body(o);f=io.BytesIO(data);astr(f);countpos=f.tell();count=u32(f)
 if count>100000:raise ValueError('oversized preloads')
 ptrs=[(i32(f),q64(f)) for _ in range(count)];after=f.tell()
 valid=[x not in removed for x in ptrs];prefix=[0]
 for v in valid:prefix.append(prefix[-1]+v)
 out=bytearray(data[:countpos]+struct.pack('<I',prefix[-1])+b''.join(pp(newshader[1],newshader[0]) if x==oldshader else pp(x[1],x[0]) for x,v in zip(ptrs,valid) if v))
 tail=bytearray(data[after:]);g=io.BytesIO(tail)
 def adjust():
  off=g.tell();idx,n=i32(g),i32(g)
  if not 0<=idx<=idx+n<=count:raise ValueError('invalid preload range')
  struct.pack_into('<ii',tail,off,prefix[idx],prefix[idx+n]-prefix[idx])
  ptr=(i32(g),q64(g))
  if ptr in removed:raise ValueError('deleted optic is a container asset')
 n=u32(g)
 if n>10000:raise ValueError('invalid bundle container count')
 for _ in range(n):astr(g);adjust()
 adjust() # main asset
 g.read(4) # runtime compatibility
 astr(g) # assetBundleName
 off=g.tell();n=u32(g)
 if n>1000:raise ValueError('invalid bundle dependency count')
 names=[astr(g) for _ in range(n)];end=g.tell()
 if dependency and dependency.lower() not in {n.lower() for n in names}:
  struct.pack_into('<I',tail,off,n+1);tail[end:end]=sstr(dependency)
 if oldshader and oldshader not in ptrs:raise ValueError('legacy shader absent from bundle preload list')
 return bytes(out)+bytes(tail)

CAMERA_MAP={'FieldOfView':('_camera','_discrete','_fieldOfView'),
 'NearClipPlane':('_camera','_nearClipPlane'),'FarClipPlane':('_camera','_farClipPlane'),
 'OpticCullingMask':('_camera','_opticCullingMask'),'OpticCullingMaskScale':('_camera','_opticCullingMaskScale'),
 'CameraLodBiasController':('_camera','_cameraLodBiasController'),'LodBiasFactor':('_camera','_lodBiasFactor')}
EFFECT_MAP={'ChromaticAberration':('_chromaticAberrationSettings','_isEnabled'),'ChromaticAberrationAniso':('_chromaticAberrationSettings','_aniso'),
 'ChromaticAberrationShift':('_chromaticAberrationSettings','_shift'),'BloomOptimized':('_fastBloomSettings','_isEnabled'),
 'BloomOptimizedIntensity':('_fastBloomSettings','_intensity'),'BloomOptimizedThreshold':('_fastBloomSettings','_threshold'),
 'BloomOptimizedBlurSize':('_fastBloomSettings','_blurSize'),'FastVignette':('_fastVignetteSettings','_isEnabled'),
 'UltimateBloom':('_ultimateBloomSettings','_isEnabled'),'Fisheye':('_fisheyeSettings','_isEnabled'),'Tonemapping':('_tonemappingSettings','_isEnabled'),
 'White':('_tonemappingSettings','_white'),'AdaptionSpeed':('_tonemappingSettings','_adaptionSpeed'),
 'ExposureAdjustment':('_tonemappingSettings','_exposureAdjustment'),'MiddleGrey':('_tonemappingSettings','_middleGrey'),
 'AdaptiveTextureSize':('_tonemappingSettings','_adaptiveTextureSize'),'Type':('_tonemappingSettings','_type')}

def migrate(a,stock,notes,scan=False):
 if not stock or not a.tree or a.version not in (21,22):return a.b,0,None
 roles={}
 for o in a.objects:
  if o.cls!=114:continue
  r=verified_role(a,o)
  if r and r[0]=='CollimatorSight':return a.b,0,None # hybrid requires its own verified graph migration
  if r and r[0] in OLD_ROLES:roles[o.pid]=(r[0],r[1],o)
 if not any(r[0]=='ScopeData' for r in roles.values()):return a.b,0,None
 # Exact legacy discrete scope materials only, located by both the old ID
 # and distinctive properties. Reuse the verified stock local shader asset.
 mats=[(o,n,off,p) for o,n,off,p in a.mat_ptrs() if p[1] in (LEGACY_LENS,8915825643343254485) and p[0]>0 and all(sstr(k) in a.body(o) for k in LENS_SIGNATURE)]
 if len(mats)!=1:
  notes.append('REVIEW legacy optic: no unique verified decorative lens material; preserved.')
  return a.b,0,None
 mo,mname,moff,oldshader=mats[0]
 if any(o.pid!=mo.pid and p==oldshader for o,_,_,p in a.mat_ptrs()):raise ValueError("legacy shader also serves an unverified material")
 decor=[o for o in a.objects if o.cls in (23,137) and pp(mo.pid) in a.body(o)]
 if len(decor)!=1:raise ValueError('ambiguous legacy decorative lens renderer')
 # The TA01 legacy glass shares a body mesh. Never swap/reorder slots or
 # replace mesh geometry to fake a dedicated glass renderer.
 dr=decor[0];drbody=a.body(dr);drfields=fields(tree_for(a,dr),drbody)
 slots=get(drbody,drfields,'m_Materials')
 count=struct.unpack_from('<I',slots)[0]
 if len(slots)!=4+12*count or sum(pointer(slots,4+12*i)==(0,mo.pid) for i in range(count))!=1:
  raise ValueError('unverified decorative glass material slot')
 if count>1:
  notes.append(f'REVIEW shared decorative glass/body renderer: {mname}; original {count} material slots and geometry preserved. Verify body visibility and glass fading in ADS.')
 edits={};deleted=set();type_changes={};converted=set();groups={}
 for pid,(role,sc,o) in roles.items():groups.setdefault(o.typeindex,[]).append(o)
 for pid,(role,sc,o) in roles.items():
  if role!='OpticSight':continue
  body=a.body(o);sp=fields(tree_for(a,o),body)
  if 'ScopeData' not in [k[0] for k in sp if len(k)==1]:continue
  dataobj=local(a,field_pointer(body,sp,'ScopeData'),{114})
  if dataobj.pid not in roles or roles[dataobj.pid][0]!='ScopeData' or dataobj.pid in converted:raise ValueError('unverified scope data ownership')
  _,dscript,_=roles[dataobj.pid];d=a.body(dataobj);ds=fields(tree_for(a,dataobj),d)
  for name in ('Reticle','NightVisionData','ThermalVisionData'):
   if field_pointer(d,ds,name)!=(0,0):raise ValueError('legacy special optic data not supported')
  fx=local(a,field_pointer(d,ds,'PostEffectsData'),{114})
  go=local(a,field_pointer(d,ds,'#374'),{1})
  ps,off=go_components(a,go);cams=[roles[p][2] for f,p in ps if f==0 and p in roles and roles[p][0]=='ScopeCameraData']
  if len(cams)!=1 or fx.pid not in roles or roles[fx.pid][0]!='ScopeEffectsData' or (0,fx.pid) not in ps or (0,dataobj.pid) not in ps:raise ValueError('unverified legacy camera/effects components')
  cam=cams[0]
  if cam.pid in deleted or fx.pid in deleted:raise ValueError('shared scope camera/effects data')
  c=a.body(cam);cs=fields(tree_for(a,cam),c);e=a.body(fx);es=fields(tree_for(a,fx),e)
  if field_pointer(c,cs,'#374')!=(0,go.pid) or field_pointer(e,es,'#374')!=(0,go.pid):raise ValueError('optic components on different nodes')
  if any(get(e,es,key)[0] for key in ('FastVignette','Fisheye','UltimateBloom')):raise ValueError('enabled legacy effect needs custom migration')
  fov=struct.unpack('<f',get(c,cs,'FieldOfView'))[0]
  near=struct.unpack('<f',get(c,cs,'NearClipPlane'))[0]
  far=struct.unpack('<f',get(c,cs,'FarClipPlane'))[0]
  if not(0.05<=fov<=150 and 0.00001<=near<far<=100000):raise ValueError('invalid original optic camera values')
  if field_pointer(body,sp,'LensRenderer')==(0,decor[0].pid):raise ValueError('decor and reticle renderer are not distinct')
  local(a,field_pointer(body,sp,'LensRenderer'),{23,137});local(a,field_pointer(body,sp,'ScopeTransform'),{4})
  sr=stock['settings'];nr=stock['sight'];settings=bytearray(sr['data']);sight=bytearray(nr['data'])
  for key in BASE_FIELDS:
   put(settings,sr['spans'],(key,),get(d,ds,key))
   put(sight,nr['spans'],(key,),get(body,sp,key))
  for src,dst in CAMERA_MAP.items():put(settings,sr['spans'],dst,get(c,cs,src))
  for src,dst in EFFECT_MAP.items():put(settings,sr['spans'],('_postEffects',)+dst,get(e,es,src))
  for key in ('LensRenderer','ScopeTransform','DistanceToCamera','IsThermalSightAvailableAt45Degrees'):
   put(sight,nr['spans'],(key,),get(body,sp,key))
  put(sight,nr['spans'],('DecorLensRenderer',),pp(decor[0].pid))
  put(sight,nr['spans'],('_opticSettings',),pp(dataobj.pid))
  edits[dataobj.pid]=bytes(settings);edits[o.pid]=bytes(sight)
  edits[dscript.pid]=script_body(a,dscript,sr);edits[sc.pid]=script_body(a,sc,nr)
  type_changes[dataobj.typeindex]=sr;type_changes[o.typeindex]=nr
  converted.update((dataobj.pid,o.pid));deleted.update((cam.pid,fx.pid))
  retained=[x for x in ps if x not in {(0,cam.pid),(0,fx.pid)}]
  edits[go.pid]=struct.pack('<I',len(retained))+b''.join(pp(p,f) for f,p in retained)+a.body(go)[off:]
  notes.append(f'Optic mode migrated: {go_name(a,go)} | original {fov:g}° camera FOV, clip planes, lens/reticle, effects and mode links preserved.')
 if not converted:return a.b,0,None
 # Entire original scope graph must be migrated as a unit.
 if any(o.pid not in converted for role,_,o in roles.values() if role in ('ScopeData','OpticSight')):raise ValueError('incomplete legacy scope graph')
 for ti in type_changes:
  if any(o.pid not in converted for o in a.objects if o.typeindex==ti):raise ValueError('shared legacy optic type record')
 # Keep obsolete MonoScript records: the serialized type/script
 # index table still references them. Only remove their live component
 # instances from object and preload tables, preserving indices.
 # No user-defined material or mesh is replaced, just the obsolete shader PPtr.
 cab,newpid=stock['shader'];newext=None if cab in a.externals else cab
 newshader=(a.externals.index(cab)+1 if not newext else len(a.externals)+1,newpid)
 m=bytearray(a.body(mo));struct.pack_into('<iq',m,moff,*newshader);edits[mo.pid]=bytes(m)
 bundles=[o for o in a.objects if o.cls==142]
 if len(bundles)!=1:raise ValueError('expected one bundle manifest')
 edits[bundles[0].pid]=bundle_body(a,bundles[0],{(0,p) for p in deleted},oldshader,newshader,cab.rsplit('/',1)[-1].lower())
 # Reject any remaining pointer to a removed object across all retained bodies.
 for o in a.objects:
  if o.pid in deleted:continue
  raw=edits.get(o.pid,a.body(o))
  if any(pp(pid) in raw for pid in deleted):raise ValueError('unhandled reference to obsolete optic component')
 staged=Asset(a.rebuild(edits,newext))
 result=align_metadata(staged,type_changes,deleted);check=Asset(result)
 if set(check.byid)!=set(a.byid)-deleted or check.externals!=staged.externals:raise ValueError('optic object table validation failed')
 for o in check.objects:
  if check.body(o)!=edits.get(o.pid,a.body(a.byid[o.pid])):raise ValueError('optic object body verification failed')
  if o.typeindex in type_changes and check.trees[o.typeindex]!=type_changes[o.typeindex]['tree']:raise ValueError('optic schema verification failed')
 for pid in converted:
  o=check.byid[pid];r=verified_role(check,o);ref=type_changes[o.typeindex]
  if r is None or r[2]!=ref['identity'] or r[4]!=ref['property_hash']:raise ValueError('optic script identity verification failed')
  fields(check.trees[o.typeindex],check.body(o))
 if any(pointer(check.body(o),off)!=newshader for o,n,off,p in check.mat_ptrs() if o.pid==mo.pid):raise ValueError('optic shader verification failed')
 notes.append(f'Optic migration VERIFIED: {len(converted)//2} discrete mode(s), {len(deleted)} obsolete component instances removed; {mname} now uses local stock OpticLens shader.')
 return (a.b if scan else result),len(converted)+1,stock['dependency']
