"""Repair invalid stock effect references without replacing custom effects.
The reference IDs and roles are read from the installed stock Unity 6
weapon containers and, when present, their actual effect dependency CABs.
Only exact same-CAB, role-specific known legacy IDs or independently
verified missing IDs are changed. Null optional references are preserved.
"""
from pathlib import Path
import struct
from collections import defaultdict
from binary import Asset,Bundle,astr,i32,q64
from preview_schema import decode_stock_tree,renderer_offset
from icon_port import STOCK_PATHS
from audio_port import script_name
from shaders import update_ab

EFFECT_PATHS=(
 'assets/systems/effects/smoke.bundle',
 'assets/systems/effects/muzzleflash/muzzleflash.bundle',
 'assets/systems/effects/heathaze/defaultheathaze.bundle',
 'assets/content/weapons/wip/kibas tuning prefabs/muzzlejets_templates/default_assets.bundle',
)
# Exact old IDs observed in the supplied actual WTT samples.
# Each known ID is only eligible in the matching component field and
# the same CAB as a verified modern stock weapon's reference.
KNOWN={
 'MuzzleSmoke.Material':{-4235262267500873364},
 'MuzzleManager.JetMaterial':{-5450438927989747346,1950614428623068356},
 'WeaponPrefab.DefaultMuzzlePrefab':{3588260825242824826},
 'WeaponPrefab.DefaultSmokeport':{4971412153353230903},
 'WeaponPrefab.DefaultHeatHazeEffect':{2436689972398973056},
}
CLASSES={k:(21 if k.startswith('Muzzle') else 1) for k in KNOWN}
ROLE_NAMES={'WeaponPrefab','MuzzleSmoke','MuzzleManager'}

def units(path):
 z=Bundle(Path(path).read_bytes())
 for cab,b in z.files():
  if not cab.endswith(('.resource','.resS')):yield z.revision,cab,Asset(b)
def roles(a,external=None):
 scripts=a.scripts()
 for o in a.objects:
  if o.cls!=114:continue
  f=a.reader(o);f.seek(16);fid,sid=i32(f),q64(f)
  n=scripts.get(sid) if fid==0 else script_name(a,fid,sid,external)
  if n in ROLE_NAMES:yield o,n
def fields(a,o):
 t=decode_stock_tree(a.type_records[o.typeindex][-1])[0] if a.version==23 else a.trees[o.typeindex]
 return [(n,typ,sz) for l,typ,n,sz,m in t if l==1 and not n.startswith('#')]
def locations(a,o,n):
 fs=fields(a,o)
 f=a.reader(o);f.seek(28);astr(f)
 if n in ('MuzzleSmoke','MuzzleManager'):
  name='Material' if n=='MuzzleSmoke' else 'JetMaterial'
  if not fs or fs[0]!=(name,'PPtr<$Material>',12):return
  pos=f.tell();yield n+'.'+name,pos,(i32(f),q64(f));return
 prefix=['PoolHistory','Colliders','_originallyEnabledComponents','RegisteredComponentsToClean']
 names=[x[0] for x in fs]
 if names[:5]==prefix[:2]+['Renderers']+prefix[2:]:prefix=names[:5]
 elif names[:4]!=prefix:return
 ptrs=['_weaponObject','_weaponObjectSimple','_originalAnimatorController','_animatorSimple','_animatorSpirit','_fastAnimatorControllerBinaryData','_avatar','RestSettings','DefaultMuzzlePrefab','DefaultSmokeport','DefaultHeatHazeEffect']
 if names[len(prefix):len(prefix)+len(ptrs)]!=ptrs or any(x[2]!=12 for x in fs[len(prefix):len(prefix)+len(ptrs)]):return
 nstrings=i32(f)
 if not 0<=nstrings<=10000:return
 for _ in range(nstrings):astr(f)
 for _ in prefix[1:]:
  count=i32(f)
  if not 0<=count<=10000:return
  f.seek(count*12,1)
 for key in ptrs:
  pos=f.tell();ref=i32(f),q64(f)
  if key.startswith('Default'):yield 'WeaponPrefab.'+key,pos,ref

def catalog(root):
 refs=defaultdict(set);objects={};notes=[]
 if not root:return {},{},['REVIEW effect reference game root unavailable']
 for rel in STOCK_PATHS:
  p=Path(root)/rel
  if not p.is_file():continue
  try:
   for rev,cab,a in units(p):
    if not rev.startswith('6000.'):continue
    for o,n in roles(a):
     for role,off,(fid,pid) in locations(a,o,n):
      if 0<fid<=len(a.externals) and pid:refs[role].add((a.externals[fid-1],pid))
  except Exception as e:notes.append('REVIEW effect reference '+p.name+': '+str(e))
 for rel in EFFECT_PATHS:
  p=Path(root)/rel
  if not p.is_file():continue
  try:
   for rev,cab,a in units(p):
    if rev.startswith('6000.'):objects['archive:/'+cab+'/'+cab]={o.pid:o.cls for o in a.objects if o.cls in (1,21)}
  except Exception as e:notes.append('REVIEW effect dependency '+p.name+': '+str(e))
 verified={}
 for role,values in refs.items():
  if len(values)!=1:
   notes.append('REVIEW divergent stock effect references '+role);continue
  cab,pid=next(iter(values))
  if cab in objects and objects[cab].get(pid)!=CLASSES[role]:
   notes.append('REVIEW stock effect target wrong type '+role);continue
  verified[role]=(cab,pid)
  notes.append(f'Effect reference {role}: stock ID {pid}, '+('dependency object class verified' if cab in objects else 'stock component reference verified; dependency not indexed'))
 return verified,objects,notes

def patch(a,edits,notes,refs,objects,external_scripts=None):
 if not a.tree or not refs:return 0
 ptrmap={};count=0;staged={}
 for o,n in roles(a,external_scripts):
  b=bytearray(edits.get(o.pid,a.body(o)));changed=False
  for role,off,(fid,pid) in locations(a,o,n):
   target=refs.get(role)
   if not target or not pid or not 0<fid<=len(a.externals):continue
   cab,newid=target
   if cab!=a.externals[fid-1] or pid==newid:continue
   known=pid in KNOWN.get(role,set())
   if cab in objects:
    if objects[cab].get(pid)==CLASSES[role]:continue # valid alternative
    if objects[cab].get(newid)!=CLASSES[role]:continue
   elif not known:continue # no guessing based on reference alone
   old=(fid,pid);new=(fid,newid)
   if old in ptrmap and ptrmap[old]!=new:raise ValueError('ambiguous effect preload remap')
   ptrmap[old]=new;struct.pack_into('<iq',b,off,*new);changed=True;count+=1
   notes.append(f'Effect {role}: obsolete {pid} -> {newid} in same verified CAB')
  if changed:staged[o.pid]=bytes(b)
 if count:
  staged={**edits,**staged}
  n=update_ab(a,staged,ptrmap,None);edits.update(staged)
  notes.append(f'{count} effect references, {n} effect preload references remapped')
 return count
