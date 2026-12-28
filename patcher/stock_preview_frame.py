"""Read the exact local stock weapon rig frames, without editing game assets."""
from pathlib import Path
import math,struct
from binary import Bundle,Asset
from icon_port import STOCK_PATHS,role_objects,unit,rotate,same
from optic_migrate import fields,tree_for,field_pointer
from runtime_targets import go_name
from rig_frame import measure,consistent,dot,sub,scale

AK_FAMILY = {
    'weapon_izhmash_akm_762x39_container.bundle',
    'weapon_izhmash_akmn_762x39_container.bundle',
    'weapon_izhmash_akms_762x39_container.bundle',
    'weapon_izhmash_akmsn_762x39_container.bundle',
    'weapon_molot_akm_vpo_209_366tkm_container.bundle',
    'weapon_molot_vepr_km_vpo_136_762x39_container.bundle',
}
def stock_paths(root):
    root=Path(root)
    paths={root/rel for rel in STOCK_PATHS if (root/rel).is_file()}
    weapons=root/'assets/content/weapons'
    if weapons.is_dir():
        # Only stock weapon directory, fixed reference names, not mod assets.
        for p in weapons.rglob('*_container.bundle'):
            if p.name.casefold() in AK_FAMILY and p.is_file():paths.add(p)
    return sorted(paths)

def to_container(a,model,container,axis,up,simple=None):
    transforms={}
    bygo={}
    for o in a.objects:
        if o.cls!=4:continue
        b=a.body(o)
        if len(b)<68:continue
        gf,g=struct.unpack_from('<iq',b);pf,parent=struct.unpack_from('<iq',b,len(b)-12)
        if gf or pf:continue
        bygo[g]=o.pid;transforms[o.pid]=(struct.unpack_from('<4f',b,12),struct.unpack_from('<3f',b,40),parent)
    t=bygo.get(model);root=bygo.get(container);seen=set()
    if not t or not root:return None
    # Unity 6 stock prefabs can reference separate serialized roots rather than
    # child transforms. Require independent roots, same full/simple orientation
    # and uniform positive scales before reading their common local frame.
    if simple and simple!=model and simple!=container and t!=root:
        st=bygo.get(simple)
        if st and st in transforms and t in transforms and root in transforms:
            mq,ms,mp=transforms[t];sq,ss,sp=transforms[st];rq,rs,rp=transforms[root]
            uniform=lambda v:all(math.isfinite(x) and x>0 for x in v) and max(v)/min(v)<1.001
            if mp==sp==rp==0 and all(uniform(v) for v in (ms,ss,rs)) and same(unit(mq),unit(sq)) and same(unit(rq),(0,0,0,1)):
                # Detached prefab's own local axes, not its arbitrary serialized world position.
                f=rotate(mq,axis);u=rotate(mq,up)
                f=unit(f) if f else None
                u=unit(sub(u,scale(f,dot(u,f)))) if f and u else None
                return (f,u) if f and u else None
    while t!=root:
        if t in seen or t not in transforms:return None
        seen.add(t);q,s,t=transforms[t]
        # Reject mirrored/non-uniform transforms; frame axes must be orthogonal.
        if not all(math.isfinite(x) and x>0 for x in s) or max(s)/min(s)>1.001:return None
        axis=rotate(q,axis);up=rotate(q,up)
        if axis is None or up is None:return None
    a1=unit(axis);u=unit(sub(up,scale(a1,dot(up,a1)))) if a1 else None
    return (a1,u) if a1 and u else None

def catalog(root):
    frames=[];notes=[]
    if not root:return None,notes
    for p in stock_paths(root):
        try:
            z=Bundle(p.read_bytes())
            if not z.revision.startswith('6000.'):continue
            for cab,b in z.files():
                if cab.endswith(('.resource','.resS')):continue
                a=Asset(b)
                if a.version!=23 or not a.tree:continue
                for o,go,name in role_objects(a):
                    if name!='WeaponPrefab' or go[0]:continue
                    d=a.body(o);sp=fields(tree_for(a,o),d);fid,pid=field_pointer(d,sp,'_weaponObject')
                    if fid or not pid:continue
                    axis,up,evidence=measure(a,pid,go_name)
                    if axis is None or up is None:continue
                    sf,sid=field_pointer(d,sp,'_weaponObjectSimple')
                    frame=to_container(a,pid,go[1],axis,up,sid if not sf else None)
                    if frame:frames.append(frame);notes.append('Stock native preview rig verified: '+p.name+' | '+str(evidence))
        except Exception as ex:notes.append('REVIEW stock native preview frame '+p.name+': '+str(ex))
    if not frames:return None,notes+['REVIEW no stock native two-axis rig frame; use screen-space orientation only.']
    axis=consistent([x[0] for x in frames],.98);up=consistent([x[1] for x in frames],.98)
    if not axis or not up or any(dot(axis,a)<.98 or dot(up,u)<.98 for a,u in frames):
        return None,notes+['REVIEW stock weapon frames disagree; no shared native local-axis assumption.']
    up=unit(sub(up,scale(axis,dot(up,axis))))
    if not up:return None,notes
    return (axis,up),notes
