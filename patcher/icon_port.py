"""Repair the icon camera only. Never rotate the weapon rig or inventory slot."""
from __future__ import annotations
import math,struct
from pathlib import Path
from binary import Asset,Bundle,i32,q64,astr
from audio_port import script_name

STOCK_PATHS=(
 'assets/content/weapons/akm/weapon_izhmash_akm_762x39_container.bundle',
 'assets/content/weapons/hk416/weapon_hk_416a5_556x45_ral8k_container.bundle',
)
def norm(q):return math.sqrt(sum(x*x for x in q))
def unit(q):
    if not all(math.isfinite(x) for x in q) or norm(q)<1e-6:return None
    return tuple(x/norm(q) for x in q)
def same(a,b,tol=.0005):
    return a is not None and b is not None and abs(sum(x*y for x,y in zip(a,b)))>=1-tol
def mul(a,b):
    x,y,z,w=a;X,Y,Z,W=b
    return (w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z)
def role_objects(a,external_scripts=None):
    scripts=a.scripts()
    for o in a.objects:
        if o.cls!=114:continue
        f=a.reader(o);go=(i32(f),q64(f));f.seek(16);fid=i32(f);sid=q64(f)
        name=scripts.get(sid) if fid==0 else script_name(a,fid,sid,external_scripts)
        if name in ('PreviewPivot','WeaponPrefab'):yield o,go,name
def stock_catalog(root):
    """Use installed Unity 6 camera orientation, not a guessed universal angle."""
    out=[];notes=[]
    if not root:return out,notes
    for rel in STOCK_PATHS:
        p=Path(root)/rel
        if not p.is_file():continue
        try:
            z=Bundle(p.read_bytes())
            if not z.revision.startswith('6000.'):raise ValueError('not Unity 6')
            for cab,raw in z.files():
                if cab.endswith(('.resource','.resS')):continue
                a=Asset(raw);roles=list(role_objects(a))
                guns={go for _,go,name in roles if name=='WeaponPrefab'}
                for o,go,name in roles:
                    if name!='PreviewPivot' or go not in guns:continue
                    b=a.body(o)
                    # Verified Unity 6 PreviewPivot includes trailing overrideIcon PPtr.
                    if len(b)!=144 or b[28:32]!=bytes(4) or b[96] not in (0,1) or b[124] not in (0,1):continue
                    q=unit(struct.unpack_from('<4f',b,100))
                    if q and abs(norm(struct.unpack_from('<4f',b,100))-1)<.01:out.append(q)
            notes.append('Icon reference checked: '+p.name)
        except Exception as e:notes.append('REVIEW icon reference '+p.name+': '+str(e))
    if not out:notes.append('Icon camera: no verified stock weapon orientation; correcting only non-unit quaternions.')
    return out,notes
def supported(a,o):
    names=[(l,n,s) for l,t,n,s,m in a.trees[o.typeindex] if l==1 and not n.startswith('#')]
    expected=[(1,'pivotPosition',12),(1,'pivotRotation',16),(1,'scale',12),(1,'SpawnPosition',12),(1,'Icon',42)]
    children=[(n,s) for l,t,n,s,m in a.trees[o.typeindex] if l==2 and n in ('position','hasOffset','rotation','boundsScale','perspective','orthographic','orthographicSize')]
    modern=names==expected[:-1]+[(1,'Icon',54)] and o.size==144
    legacy=names==expected and o.size==132
    return (modern or legacy) and children==[('position',12),('hasOffset',1),('rotation',16),('boundsScale',4),('perspective',4),('orthographic',1),('orthographicSize',4)]
def plan_rotation(q,stock,is_weapon):
    u=unit(q);refs=[r for r in stock if r is not None];stock_agree=bool(refs) and all(same(refs[0],r) for r in refs)
    if u is None:
        return (refs[0],'invalid weapon icon quaternion restored to verified stock camera') if is_weapon and stock_agree else (None,'REVIEW invalid icon quaternion; no unique camera reference')
    if is_weapon and stock_agree and not same(u,refs[0]):
        ref=refs[0]
        # Only an unambiguous quarter-/half-turn of the verified stock view is repaired.
        # Both pre/post compositions are checked because legacy authors stored either convention.
        for angle in (math.pi/2,-math.pi/2,math.pi):
            roll=(0,0,math.sin(angle/2),math.cos(angle/2))
            if same(u,mul(roll,ref),.00005) or same(u,mul(ref,roll),.00005):
                return ref,'quarter-/half-turn icon camera corrected to verified stock view'
    if abs(norm(q)-1)>.01:
        return u,'icon quaternion normalized without changing angle'
    if is_weapon and stock_agree and not same(u,refs[0]):
        return None,'REVIEW custom icon camera differs from stock; intentional view possible, preserved'
    return None,'valid icon rotation'
def rotate(q,v):
 q=unit(q)
 if q is None:return None
 return mul(mul(q,(*v,0.0)),(-q[0],-q[1],-q[2],q[3]))[:3]

def weapon_axis(a,root_go):
 """Measure barrel axis in the prefab's root frame from actual rig markers."""
 gos={};trans={};go_to_t={}
 for o in a.objects:
  if o.cls==1:
   f=a.reader(o)
   try:
    n=i32(f)
    if not 0<=n<=256:continue
    f.seek(4+n*12+4);gos[o.pid]=astr(f).casefold()
   except Exception:continue
  if o.cls==4:
   b=a.body(o)
   if len(b)<68:continue
   gf,go=struct.unpack_from('<iq',b,0);q=struct.unpack_from('<4f',b,12);p=struct.unpack_from('<3f',b,28);s=struct.unpack_from('<3f',b,40)
   pf,parent=struct.unpack_from('<iq',b,len(b)-12)
   if gf or pf or not unit(q) or not all(math.isfinite(x) for x in p+s):continue
   trans[o.pid]=(q,p,s,parent);go_to_t[go]=o.pid
 root=go_to_t.get(root_go)
 if not root:return None
 def point(t):
  p=(0.,0.,0.);seen=set()
  while t!=root:
   if t in seen or t not in trans or len(seen)>150:return None
   seen.add(t);q,offset,scale,parent=trans[t]
   p=rotate(q,tuple(x*y for x,y in zip(p,scale)))
   if p is None:return None
   p=tuple(x+y for x,y in zip(p,offset));t=parent
  return p
 chamber=[];muzzle=[]
 for go,name in gos.items():
  if name not in ('patron_in_weapon','fireport','mod_muzzle','muzzleflash_000','muzzle','muzzle_flash'):continue
  t=go_to_t.get(go)
  if t is None:continue
  p=point(t)
  if p is None:continue
  if name=='patron_in_weapon':chamber.append(p)
  else:muzzle.append(p)
 axes=[]
 for c in chamber:
  for m in muzzle:
   v=tuple(x-y for x,y in zip(m,c));length=norm(v)
   if .035<=length<=2.0:axes.append(tuple(x/length for x in v))
 if not axes:return None
 v=axes[0]
 if any(sum(x*y for x,y in zip(v,w))<.96 for w in axes):return None
 return v

def projected_bad(q,axis):
 # Require both quaternion conventions to agree before changing the angle.
 # Stock weapon previews use a side view; a barrel pointing into the
 # camera, or nearly vertical on screen, cannot fill a horizontal icon.
 u=unit(q)
 if not u:return False
 inv=(-u[0],-u[1],-u[2],u[3])
 views=[rotate(x,axis) for x in (u,inv)]
 return all(abs(v[0])<.60 or abs(v[1])>.55 for v in views)

def projected_good(q,axis):
 u=unit(q)
 if not u:return False
 views=[rotate(x,axis) for x in (u,(-u[0],-u[1],-u[2],u[3]))]
 return all(abs(v[0])>.75 and abs(v[1])<.28 for v in views)

def weapon_model_root(a,o):
 names=[n for l,t,n,sz,m in a.trees[o.typeindex] if l==1 and not n.startswith('#')]
 legacy=['PoolHistory','Colliders','_originallyEnabledComponents','RegisteredComponentsToClean','_weaponObject']
 modern=['PoolHistory','Colliders','Renderers','_originallyEnabledComponents','RegisteredComponentsToClean','_weaponObject']
 if names[:len(modern)]==modern:vector_count=4
 elif names[:len(legacy)]==legacy:vector_count=3
 else:return None
 try:
  f=a.reader(o);f.seek(28);astr(f)
  n=i32(f)
  if not 0<=n<=256:return None
  for _ in range(n):astr(f)
  for _ in range(vector_count):
   n=i32(f)
   if not 0<=n<=10000:return None
   f.seek(n*12,1)
  fid,pid=i32(f),q64(f)
  return pid if fid==0 and pid in a.byid and a.byid[pid].cls==1 else None
 except Exception:return None

def patch(a,edits,notes,stock,external_scripts=None,scan=False):
    if not a.tree:return 0,0
    roles=list(role_objects(a,external_scripts));guns={go:o for o,go,n in roles if n=='WeaponPrefab'}
    count=checked=0
    for o,go,name in roles:
        if name!='PreviewPivot':continue
        checked+=1
        if not supported(a,o):
            notes.append(f'REVIEW icon {o.pid}: unsupported PreviewPivot schema');continue
        b=a.body(o)
        if b[28:32]!=bytes(4) or b[96] not in (0,1) or b[124] not in (0,1):
            notes.append(f'REVIEW icon {o.pid}: unknown icon field layout');continue
        q=struct.unpack_from('<4f',b,100)
        dest,msg=plan_rotation(q,stock,go in guns)
        # Extend beyond exact 90-degree rolls: verify the actual chamber-to-
        # muzzle axis when a custom weapon camera is visibly foreshortened.
        # Correct only the icon camera; never alter the weapon pose.
        if dest is None and go in guns and go[0]==0 and stock and all(same(stock[0],r) for r in stock):
            if not same(unit(q),stock[0]):
                model=weapon_model_root(a,guns[go]);axis=weapon_axis(a,model or go[1])
                if axis and projected_bad(q,axis) and projected_good(stock[0],axis):
                    dest=stock[0];msg='weapon icon side view repaired from verified chamber-to-muzzle geometry' 
        if dest is not None:
            count+=1;notes.append(f'Icon {o.pid}: {msg}')
            if not scan:edits[o.pid]=b[:100]+struct.pack('<4f',*dest)+b[116:]
        elif msg.startswith('REVIEW'):notes.append(f'{msg} ({o.pid})')
    return count,checked
