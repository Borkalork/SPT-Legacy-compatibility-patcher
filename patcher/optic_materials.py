"""Evidence-based optic shader roles for SPT 5.0.x.

Profiles verified against user-supplied Unity 6 EXPS3, XPS3 and HHS-1
materials and the stock shader catalog. No assets or textures are copied.
Distinguish transparent glass, collimator, magnifying reticle and native
magnifier glass; never choose a role from display names alone.
"""
from collections import defaultdict
import struct

GLASS='Custom/OpticGlass'
COLLIMATOR='CW FX/Collimator'
SIGHT='CW FX/OpticSight'
LENS='CW FX/OpticLens'
BACK='CW FX/BackLens'
BASE_IDS={GLASS:8915825643343254485,COLLIMATOR:-2722526519530541388,
          SIGHT:5186746345875867476,BACK:-1356647046583416465}
NATIVE_LENS_ID=7926225214819348105
LEGACY_LENS_ID=-9032217959805226132
LENS_IDS={NATIVE_LENS_ID,LEGACY_LENS_ID}
# All names are fields stored in stock materials, not guesses from names
# or renderer geometry. Textures may be null only where the stock/legacy
# layout permits them; reticles require the original mark texture.
PROFILES={
 GLASS: (('_FresAdd','_FresPow','_NormalHideness','_Shininess','_SpecPower','_SwitchToSightMultiplier'),
         ('_Color','_ReflectColor','_SpecColor'),('_Cube','_MainTex','_SpecTex'),()),
 COLLIMATOR: (('_HDR','_MarkScale'),('_Color','_MarkShift'),
              ('_MarkTex','_FadeTex','_NoiseTex'),('_MarkTex',)),
 SIGHT: (('_MarkLightness','_NormalHideness'),('_ShiftDirection','_Shifts','_Scales'),
         ('_MarkTex','_MaskTex','_MaskTex2'),('_MarkTex',)),
 LENS: (('_FresnelPower','_SwitchToSight'),('_MainColor','_FresnelColor'),('_EnvTex',),('_EnvTex',)),
}

def parsed_properties(a,o):
    """Exact typed saved-property entries; fail closed on malformed layouts."""
    from ads_port import parse
    d,_=parse(a,o)
    saved=d['m_SavedProperties']
    groups={}
    for kind in ('m_Floats','m_Colors','m_TexEnvs'):
        group={}
        for entry in saved[kind]:
            key=entry['#155'];value=entry['#778']
            if not isinstance(key,str) or key in group:raise ValueError('ambiguous saved material property')
            group[key]=value
        groups[kind]=group
    floats,colors,tex=(groups[k] for k in ('m_Floats','m_Colors','m_TexEnvs'))
    bound=set()
    for name,value in tex.items():
        p=value['m_Texture']
        if p['m_PathID'] and 0<=p['m_FileID']<=len(a.externals):
            # A local non-null mark must actually reference a texture.
            if p['m_FileID']==0:
                pid=p['m_PathID']
                if pid>=2**63:pid-=2**64
                obj=a.byid.get(pid)
                if obj is None or obj.cls not in (27,28,84,89,117,187,188):continue
            bound.add(name)
    return set(floats),set(colors),set(tex),bound

def matches(properties):
    if properties is None:return []
    floats,colors,tex,bound=map(set,properties)
    return [role for role,(f,c,t,b) in PROFILES.items() if
            set(f)<=floats and set(c)<=colors and set(t)<=tex and set(b)<=bound]

def base_verified(engine,role):
    if not engine or role not in BASE_IDS:return False
    pid=BASE_IDS[role]
    return engine.ids.get(pid)==role and list(engine.by_name.get(role,()))==[pid]

def choose(properties,engine,*,native_identity=False):
    """Pick only a single compatible profile, verified in the installed catalog.
    Native lens is known from the stock HHS-1, but not in the base shader CAB.
    A local/current native identity must be proven separately."""
    roles=matches(properties)
    if len(roles)!=1:return ''
    role=roles[0]
    if role==LENS:return LENS if native_identity else ''
    return role if base_verified(engine,role) else ''

def schema_for(a,o,engine,*,native_identity=False):
    try:return choose(parsed_properties(a,o),engine,native_identity=native_identity)
    except (ValueError,KeyError,IndexError,TypeError,OverflowError,struct.error,AttributeError):return ''

def plan_base_repairs(a,engine,materials):
    """Only replace stale *base-game* references with unanimous typed profiles.
    Any differing material sharing a PPtr blocks its preload remap.
    Keep discrete optic lens migration's separate legacy/native IDs untouched.
    """
    groups=defaultdict(list)
    for o,name,pos,ref in materials:
        fid,pid=ref
        if not pid or pid in LENS_IDS or pid in engine.ids:continue
        if not 0<fid<=len(a.externals) or a.externals[fid-1]!=engine.path:continue
        groups[ref].append(o)
    out={}
    for ptr,objects in groups.items():
        roles={schema_for(a,o,engine) for o in objects}
        if len(roles)==1:
            role=next(iter(roles))
            if role in (GLASS,COLLIMATOR,SIGHT):out[ptr]=(BASE_IDS[role],role)
    return out
