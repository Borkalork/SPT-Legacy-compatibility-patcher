"""Fail-closed material integrity checks for a locally rebuilt Unity bundle.

A change is allowed to move a verified shader pointer, not to change original
material properties, texture objects or texture data. Validate original CAB
references and expose pre-existing missing local/custom texture references.
"""
from binary import Asset, Bundle
from ads_port import parse
import struct

TEXTURE_TYPES={27,28,84,89,117,187,188}
RESOURCE_SUFFIXES=(".resource",".resS")

def pointer(ref):
    if not isinstance(ref,dict):raise ValueError("invalid PPtr")
    f,p=ref["m_FileID"],ref["m_PathID"]
    if p>=2**63:p-=2**64
    return f,p

def saved_textures(a,o):
    d,_=parse(a,o)
    result={}
    for entry in d["m_SavedProperties"]["m_TexEnvs"]:
        k=entry["#155"]
        if k in result:raise ValueError("duplicate saved texture property")
        result[k]=pointer(entry["#778"]["m_Texture"])
    return result

def shader_identity(a,ref):
    fid,pid=ref
    if fid<0 or fid>len(a.externals):raise ValueError("invalid shader file ID")
    return (a.externals[fid-1] if fid else None,pid)

def audit_materials(a,cab,graph,notes):
    """Report missing pointers where the original referenced CAB is verifiable.
    Never guess identities in external stock data not locally indexed."""
    checked=0
    for o,name,_,ref in a.mat_ptrs():
        try:
            shader_identity(a,ref)
            if not ref[1] or (ref[0]==0 and (ref[1] not in a.byid or a.byid[ref[1]].cls!=48)):
                notes.append(f"REVIEW MATERIAL {cab} / {name} ({o.pid}): missing local shader {ref}")
            for prop,(fid,pid) in saved_textures(a,o).items():
                if not pid:continue # optional/unassigned maps are not missing textures
                checked+=1
                if fid==0:
                    obj=a.byid.get(pid)
                    if obj is None or obj.cls not in TEXTURE_TYPES:
                        notes.append(f"REVIEW TEXTURE {cab} / {name} ({o.pid}) / {prop}: missing local texture {pid}")
                elif not 0<fid<=len(a.externals):
                    notes.append(f"REVIEW TEXTURE {cab} / {name} ({o.pid}) / {prop}: invalid file ID {fid}")
                else:
                    ext=a.externals[fid-1].rsplit("/",1)[-1]
                    catalog=graph.get("textures",{}).get(ext)
                    if catalog is not None and pid not in catalog:
                        notes.append(f"REVIEW TEXTURE {cab} / {name} ({o.pid}) / {prop}: texture {pid} missing from declared CAB {ext}")
        except (ValueError,KeyError,IndexError,TypeError,struct.error):
            # Older stripped type trees are not guessed; raw payload is still
            # protected by compare_assets when any stage changes the bundle.
            pass
    return checked

def compare_assets(before,after,allowed):
    if after.externals[:len(before.externals)]!=before.externals:
        raise ValueError("existing external CAB order changed")
    old={o.pid:(o,n,pos,ref) for o,n,pos,ref in before.mat_ptrs()}
    new={o.pid:(o,n,pos,ref) for o,n,pos,ref in after.mat_ptrs()}
    if old.keys()!=new.keys():raise ValueError("material object set changed")
    for pid,(o,n,pos,ref) in old.items():
        q,qn,qpos,qref=new[pid]
        x,y=before.body(o),after.body(q)
        if n!=qn or pos!=qpos or x[:pos]!=y[:pos] or x[pos+12:]!=y[pos+12:]:
            raise ValueError(f"{n} ({pid}): original material/texture properties changed")
        if ref!=qref:
            ident=shader_identity(after,qref)
            if ident not in allowed:raise ValueError(f"{n} ({pid}): unverified destination shader {ident}")
    old_tex={o.pid:(o.cls,before.body(o)) for o in before.objects if o.cls in TEXTURE_TYPES}
    new_tex={o.pid:(o.cls,after.body(o)) for o in after.objects if o.cls in TEXTURE_TYPES}
    if old_tex!=new_tex:raise ValueError("original texture objects changed")
    return len(old),len(old_tex)

def validate(original,converted,config):
    """Check after every stage (including animation and optic rebuilds)."""
    a,b=Bundle(original),Bundle(converted)
    old=dict(a.files());new=dict(b.files())
    if old.keys()!=new.keys():raise ValueError("bundle file/CAB set changed")
    allowed=set()
    engine=config.get("shader")
    if engine:allowed.update((engine.path,pid) for pid in engine.ids)
    stock=config.get("optic_refs",{}).get("__discrete_migration__")
    if stock and stock.get("shader"):allowed.add(tuple(stock["shader"]))
    mats=tex=0
    for name,raw in old.items():
        changed=new[name]
        if name.lower().endswith(".ress"):
            if raw!=changed:raise ValueError("streamed texture data changed: "+name)
        elif not name.endswith(RESOURCE_SUFFIXES) and raw!=changed:
            m,t=compare_assets(Asset(raw),Asset(changed),allowed)
            mats+=m;tex+=t
    return mats,tex

def texture_index(a,cab):
    """Compact exact local texture ownership + typed external saved-map PPtrs."""
    own=[[cab,o.pid] for o in a.objects if o.cls in TEXTURE_TYPES]
    refs=[]
    for o,name,_,_ in a.mat_ptrs():
        try:
            for prop,(fid,pid) in saved_textures(a,o).items():
                if pid and 0<fid<=len(a.externals):
                    refs.append([a.externals[fid-1].rsplit("/",1)[-1],pid,name,prop])
        except (ValueError,KeyError,IndexError,TypeError,struct.error):continue
    return own,refs

def recover_dependencies(entries,results):
    """A missing manifest edge can cause missing maps even with a valid shader.
    Add only a unique, exact CAB + texture object owner within the same pack.
    Preserve declared edges and reject ambiguity, self edges, and cycles."""
    from collections import defaultdict
    bykey={e["key"]:e for e in entries}
    owners=defaultdict(set)
    edges={k:set(e["dependencyKeys"]) for k,e in bykey.items()}
    for r in results:
        if r.get("status","").startswith("skipped"):continue
        for cab,pid in r.get("texture_owners",[]):
            owners[(cab,pid)].add(r["key"])
    def reachable(a,b):
        seen=set();stack=[a]
        while stack:
            node=stack.pop()
            if node==b:return True
            if node in seen:continue
            seen.add(node);stack.extend(edges.get(node,()))
        return False
    changes=[]
    for r in results:
        key=r["key"]
        if r.get("status","").startswith("skipped"):continue
        for cab,pid,mat,prop in r.get("texture_external_refs",[]):
            choices=owners.get((cab,pid),set())
            if len(choices)!=1:
                if len(choices)>1:r["notes"].append(f"REVIEW TEXTURE {mat} / {prop}: ambiguous local ownership of {cab}:{pid}")
                continue
            owner=next(iter(choices))
            if reachable(key,owner):continue
            if reachable(owner,key):
                r["notes"].append(f"REVIEW TEXTURE {mat} / {prop}: dependency {owner} would create a cycle")
                continue
            edges[key].add(owner);bykey[key]["dependencyKeys"].append(owner)
            r["notes"].append(f"TEXTURE DEPENDENCY VERIFIED: {mat} / {prop} -> {owner} ({cab}:{pid})")
            changes.append((key,owner))
    return changes
