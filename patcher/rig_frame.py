"""Measure an upright visual frame from existing custom prefab rig markers.
No firearm data, physics, animation or transforms are changed by this module.
"""
from __future__ import annotations
from collections import defaultdict
import math,struct
from icon_port import norm,unit,rotate

NAMES={'patron_in_weapon','fireport','mod_muzzle','muzzleflash_000','muzzle','muzzle_flash',
       'aim_camera','mod_scope','mod_sight_front','mod_sight_rear','mod_magazine',
       'mod_pistol_grip','mod_foregrip','mod_stock','mod_barrel','weapon','weapon_root'}

def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def scale(a,s):return tuple(x*s for x in a)
def mean(v):return unit(tuple(sum(x[i] for x in v) for i in range(3))) if v else None
def delta(a,b,minlen=.035,maxlen=2.0):
    if a is None or b is None:return None
    v=sub(b,a)
    return unit(v) if minlen<=norm(v)<=maxlen else None

def consistent(vectors,cos=.9,min_count=1):
    vec=[v for v in vectors if v]
    if len(vec)<min_count:return None
    # Unique consensus cluster, never silently resolve opposite or equal-sized competing directions.
    clusters=[tuple(i for i,w in enumerate(vec) if dot(v,w)>=cos) for v in vec]
    length=max(map(len,clusters));best=set(c for c in clusters if len(c)==length)
    if length<min_count or length*2<=len(vec) or len(best)!=1:return None
    return mean([vec[i] for i in next(iter(best))])

def solve(points,axis=None):
    """points are positions expressed in the exact full-model transform frame."""
    p={k:v[0] for k,v in points.items() if k in NAMES and len(v)==1}
    g=p.get;ch=g('patron_in_weapon')
    source='chamber/muzzle' if axis else None
    if not axis:
        axis=consistent([delta(ch,g(k)) for k in ('fireport','mod_muzzle','muzzle','muzzleflash_000','muzzle_flash')],.96)
        if axis:source='muzzle markers'
    if not axis:
        axis=delta(g('mod_sight_rear'),g('mod_sight_front'))
        if axis:source='rear/front sight'
    if not axis:
        axis=consistent([delta(g('weapon_root') or g('weapon'),ch),delta(g('mod_stock'),ch),delta(g('aim_camera'),ch)],.92,2)
        if axis:source='rear rig markers'
    if not axis:return None,None,None
    def top(a,b):
        if a is None or b is None:return None
        v=sub(a,b);v=sub(v,scale(axis,dot(v,axis)))
        return unit(v) if .006<=norm(v)<=.6 else None
    # A top marker compared with the grip below is the strongest upright signal.
    # Magazine-only direction is NOT trusted because top-/side-mounted magazines exist.
    upper=[g(k) for k in ('aim_camera','mod_scope','mod_sight_front','mod_sight_rear') if g(k) is not None]
    grip=g('mod_pistol_grip')
    upright=consistent([top(t,grip) for t in upper],.78) if grip is not None else None
    u_source='sight/grip'
    if upright is None:
        upright=consistent([top(t,ch) for t in upper],.74)
        u_source='sight/chamber'
    if upright is None:
        fore=g('mod_foregrip')
        if fore is not None:
            upright=consistent([top(t,fore) for t in upper],.78)
            u_source='sight/foregrip'
    if upright is None:return axis,None,source
    return axis,upright,source+' + '+u_source

def measure(a,root_go,go_name,axis=None):
    gos={};trans={};go_to_t={}
    for o in a.objects:
        if o.cls==1:
            n=go_name(a,o.pid)
            if n and n.casefold() in NAMES:gos[o.pid]=n.casefold()
        elif o.cls==4:
            b=a.body(o)
            if len(b)<68:continue
            gf,go=struct.unpack_from('<iq',b,0)
            q=struct.unpack_from('<4f',b,12);p=struct.unpack_from('<3f',b,28);s=struct.unpack_from('<3f',b,40)
            pf,parent=struct.unpack_from('<iq',b,len(b)-12)
            if gf or pf or not unit(q) or not all(math.isfinite(v) for v in p+s):continue
            trans[o.pid]=(q,p,s,parent);go_to_t[go]=o.pid
    root=go_to_t.get(root_go)
    if not root:return axis,None,None
    def point(t,p=(0.,0.,0.)):
        seen=set()
        while t!=root:
            if t in seen or t not in trans or len(seen)>150:return None
            seen.add(t);q,offset,scale_,parent=trans[t]
            p=rotate(q,tuple(x*y for x,y in zip(p,scale_)))
            if p is None:return None
            p=tuple(x+y for x,y in zip(p,offset));t=parent
        return p
    points=defaultdict(list)
    for pid,name in gos.items():
        t=go_to_t.get(pid);p=point(t) if t is not None else None
        if p is not None and all(math.isfinite(x) for x in p):points[name].append(p)
    axis,up,evidence=solve(points,axis)
    if axis is None or up is not None:return axis,up,evidence
    # Some side-mounted scope markers disagree with the actual top side.
    # In the user's stock-style rig the physical weapon child uses -Y toward
    # the front and +Z toward its top. Require measured alignment AND agreement
    # with the unique aim_camera/chamber offset before relying on this convention.
    weapon=[go_to_t[g] for g,n in gos.items() if n=="weapon" and g in go_to_t and point(go_to_t[g]) is not None]
    if len(weapon)==1 and all(len(points.get(k,[]))==1 for k in ("aim_camera","patron_in_weapon","weapon_root")):
        t=weapon[0];origin=point(t);front=point(t,(0.,-1.,0.));above=point(t,(0.,0.,1.))
        if front is not None and above is not None:
            f=unit(sub(front,origin));u=sub(above,origin);u=unit(sub(u,scale(axis,dot(u,axis))))
            hint=sub(points["aim_camera"][0],points["patron_in_weapon"][0])
            h=unit(sub(hint,scale(axis,dot(hint,axis))))
            if f and u and h and dot(f,axis)>.96 and dot(u,h)>.72:
                return axis,u,(evidence or "measured barrel")+" + validated weapon-axis/aim marker"
    return axis,None,evidence
