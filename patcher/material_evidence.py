"""Collect original material names and verified stock shader identities without
editing assets. Multiple conflicting identities for the same name are excluded
from runtime shader selection, rather than guessing based on object names."""
import struct

LENS_IDS=(-9032217959805226132,7926225214819348105)
SIGHT_IDS=(8707602837007464315,5186746345875867476)
BACK_IDS=(-2073665628137660563,-1356647046583416465)
LENS_SIGNATURE=("_FresAdd","_FresPow","_NormalHideness","_Shininess","_SpecPower","_SwitchToSightMultiplier","_ReflectColor","_SpecColor")

def stock_candidate(a,o,ref,engine,edited=None,local_names=None):
    from binary import sstr
    from ads_port import parse
    from optic_materials import schema_for,LENS,GLASS,NATIVE_LENS_ID,LEGACY_LENS_ID
    fid,pid=ref
    # Exact installed shader identity takes priority over a schema fallback.
    exact=''
    if engine:
        if fid==0 and local_names:
            name=local_names.get(pid)
            if name and len(engine.by_name.get(name,[]))==1:exact=name
            elif pid==NATIVE_LENS_ID and name==LENS:exact=LENS
        if not exact and edited is not None:
            if edited[0] == (a.externals.index(engine.path)+1 if engine.path in a.externals else len(a.externals)+1):
                exact=engine.ids.get(edited[1]) or ''
        if not exact and fid>0 and fid<=len(a.externals) and a.externals[fid-1]==engine.path:
            from shaders import KNOWN
            exact=engine.ids.get(pid) or engine.ids.get(KNOWN.get(pid)) or ''
        if not exact and fid>0 and fid<=len(a.externals):
            name=engine.custom.get(a.externals[fid-1],{}).get(pid)
            if name and len(engine.by_name.get(name,[]))==1:exact=name
            elif pid==NATIVE_LENS_ID and name==LENS:exact=LENS
    if exact and exact!=LENS:return exact
    # Unity 6 HHS-1/G33 lens has _EnvTex, _MainColor and _FresnelPower;
    # the legacy schema instead matches the stock EXPS3 Custom/OpticGlass.
    # Never select the modern shader for an old schema with only old fields.
    role=schema_for(a,o,engine,native_identity=(exact==LENS or pid==NATIVE_LENS_ID))
    if role:
        if exact==LENS and role not in (LENS,GLASS):return ''
        if pid==LEGACY_LENS_ID and role!=GLASS:return ''
        return role
    raw=a.body(o)
    if pid in BACK_IDS and all(sstr(k) in raw for k in ("_Color","_Offset")):
        return "CW FX/BackLens"
    if pid in SIGHT_IDS and all(sstr(k) in raw for k in ("_MarkTex","_MarkLightness","_MaskTex","_Shifts","_Scales")):
        try:
            v,_=parse(a,o)
            for entry in v["m_SavedProperties"]["m_TexEnvs"]:
                if entry["#155"]=="_MarkTex" and entry["#778"]["m_Texture"]["m_PathID"]:
                    return "CW FX/OpticSight"
        except (KeyError,ValueError,TypeError):pass
    return ""

def collect(a,engine=None,edits=None,local_names=None):
    records=[]
    for o,name,pos,ref in a.mat_ptrs():
        if not name or len(name)>200 or any(c in name for c in "\t\r\n"):continue
        edit=(edits or {}).get(o.pid)
        edited=struct.unpack_from("<iq",edit,pos) if edit is not None and len(edit)>=pos+12 else None
        try: shader=stock_candidate(a,o,ref,engine,edited,local_names)
        except (ValueError,KeyError,TypeError,IndexError,struct.error):shader=""
        if len(shader)>200 or any(c in shader for c in "\t\r\n"):shader=""
        records.append([name,shader])
    return records

def merge(rows):
    """Unknown or conflicting occurrences forbid selecting an exact shader."""
    evidence={}
    for entries in rows:
        for rec in entries:
            if not isinstance(rec,list) or len(rec)!=2:continue
            name,shader=rec
            if not isinstance(name,str) or not isinstance(shader,str) or not name or any(c in name+shader for c in "\t\r\n"):continue
            key=name.strip().casefold()
            if key:
                evidence.setdefault(key,set()).add(shader)
    return [(name,next(iter(roles)) if len(roles)==1 else "") for name,roles in sorted(evidence.items())]

def scan_installed_mod(root, shaderfile, log):
    """Read-only fallback for a server-profile mod (e.g. Epic) whose asset
    bundles are intentionally not rewritten. Never copy its assets or DLLs."""
    from pathlib import Path
    from patcher import read_manifest
    from installer import linked
    from shaders import Shaders,shader_catalog,full_names
    from binary import Bundle,Asset
    from bundle_guard import audit_materials
    root=Path(root)
    rows=[];diagnostics=[]
    try:
        _,entries,files=read_manifest(root)
        if linked(root) or linked(root/"bundles") or linked(root/"bundles.json"):raise ValueError("linked mod/manifest")
        base=Shaders(shaderfile,[],lambda _:None) if shaderfile else None
        if base:
            for key,p in files.items():
                if "shader" not in p.name.casefold() or not p.is_file() or linked(p):continue
                try:base.custom.update(shader_catalog(p.read_bytes()))
                except Exception as e:diagnostics.append(f"REVIEW {key}: shader catalog: {e}")
        checked=0
        for index,(key,p) in enumerate(files.items(),1):
            if index==1 or index%100==0:log(f"{root.name}: material evidence {index}/{len(files)}")
            try:
                if not p.is_file() or linked(p) or any(linked(q) for q in p.parents if q.is_relative_to(root)):raise ValueError("missing/linked bundle")
                blob=p.read_bytes();z=Bundle(blob)
                for cab,raw in z.files():
                    if cab.endswith((".resource",".resS")):continue
                    a=Asset(raw)
                    local=full_names(blob) if base and a.shaders() else {}
                    rows.append(collect(a,base,local_names=local))
                    checked+=audit_materials(a,cab,{},diagnostics)
            except Exception as e:
                diagnostics.append(f"REVIEW {key}: material scan {e}")
        log(f"{root.name}: read-only material scan, {len(files)} manifest bundles; {checked} texture references checked; {len(diagnostics)} review entries.")
    except Exception as e:diagnostics.append(f"REVIEW {root.name}: read-only material scan: {e}")
    return rows,diagnostics
