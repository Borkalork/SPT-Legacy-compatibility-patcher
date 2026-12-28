"""Collect exact legacy weapon prefab identities and measured barrel directions."""
from binary import i32,q64,astr
from icon_port import role_objects,weapon_axis
import math,struct
from legacy_hands import legacy_hands_controller
from rig_frame import measure

def go_name(a,pid):
    o=a.byid.get(pid)
    if o is None or o.cls!=1:return None
    f=a.reader(o);n=i32(f)
    if not 0<=n<=256:return None
    f.seek(n*12+4,1);s=astr(f)
    return s if s and len(s)<=200 and not any(c in s for c in '\r\n\t') else None

def unique_aim_marker(a,root_go):
    # Prove a single aim_camera actually lives under this full weapon model.
    go_to_dep={};parents={}
    for o in a.objects:
        if o.cls!=4:continue
        b=a.body(o)
        if len(b)<68:continue
        f,g=struct.unpack_from("<iq",b,0);pf,p=struct.unpack_from("<iq",b,len(b)-12)
        if f or pf:continue
        go_to_dep[g]=o.pid;parents[o.pid]=p
    root=go_to_dep.get(root_go)
    if root is None:return False
    matched=0
    for g,t in go_to_dep.items():
        if (go_name(a,g) or "").casefold()!="aim_camera":continue
        seen=set()
        while t and t not in seen and len(seen)<150:
            if t==root:
                matched+=1;break
            seen.add(t);t=parents.get(t)
    return matched==1

def duplicate_full_model_name(a,root_go,model):
    """Prove a same-name descendant of the referenced full model, read only."""
    transforms={};go_to_t={}
    for o in a.objects:
        if o.cls!=4:continue
        b=a.body(o)
        if len(b)<68:continue
        f,g=struct.unpack_from("<iq",b,0);pf,p=struct.unpack_from("<iq",b,len(b)-12)
        if f or pf:continue
        transforms[o.pid]=(g,p);go_to_t[g]=o.pid
    root=go_to_t.get(root_go)
    if root is None:return False
    for t,(g,parent) in transforms.items():
        if t==root or (go_name(a,g) or "").casefold()!=model.casefold():continue
        visited=set()
        while parent and parent not in visited and len(visited)<150:
            if parent==root:return True
            visited.add(parent);parent=transforms.get(parent,(None,0))[1]
    return False

def collect(a,external_scripts=None):
    out=[]
    if not a.tree or a.version not in (21,22,23):return out
    roles=list(role_objects(a,external_scripts))
    previews={go for _,go,n in roles if n=='PreviewPivot'}
    for o,go,n in roles:
        if n!='WeaponPrefab' or go[0]:continue
        from optic_migrate import tree_for
        names=[n for l,t,n,sz,m in tree_for(a,o) if l==1 and not n.startswith('#')]
        old=['PoolHistory','Colliders','_originallyEnabledComponents','RegisteredComponentsToClean','_weaponObject','_weaponObjectSimple']
        modern=old[:2]+['Renderers']+old[2:]
        if names[:len(modern)]==modern:nvec=4
        elif names[:len(old)]==old:nvec=3
        else:continue
        try:
            f=a.reader(o);f.seek(28);astr(f);count=i32(f)
            if not 0<=count<=1000:continue
            for _ in range(count):astr(f)
            for _ in range(nvec):
                count=i32(f)
                if not 0<=count<=10000:raise ValueError('invalid vector')
                f.seek(count*12,1)
            fid,pid=i32(f),q64(f);sf,sp=i32(f),q64(f)
            if fid or not pid:continue
            # Every verified legacy full model is eligible, including ones with a separate simple model.
            # The live hooks still require an exact container/model match.
            outer,inner=go_name(a,go[1]),go_name(a,pid)
            if not outer or not inner:continue
            axis=weapon_axis(a,pid)
            if axis and not all(math.isfinite(v) for v in axis):axis=None
            axis,up,evidence=measure(a,pid,go_name,axis)
            # A missing PreviewPivot is still a verified legacy WeaponPrefab;
            # the game's bounds-based icon path may be used instead.
            t={'container':outer,'model':inner,'axis':list(axis) if axis else None,
               'up':list(up) if up else None,'frame_evidence':evidence,'has_pivot':go in previews,'has_aim_marker':unique_aim_marker(a,pid),
               'duplicate_full_model_name':duplicate_full_model_name(a,pid,inner)}
            simple=go_name(a,sp) if not sf and sp and sp!=pid else None
            if simple and simple!=inner:t['simple_model']=simple
            if t not in out:out.append(t)
        except (ValueError,IndexError,KeyError):continue
    if len(out)==1:
        controller=legacy_hands_controller(a)
        if controller:out[0]["legacy_hands_controller"]=controller
    return out
