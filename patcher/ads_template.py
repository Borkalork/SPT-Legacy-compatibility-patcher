"""Migrate a stale animated-ADS mode only for assets proven to lack its path.

The SPT 5.0 interop exposes WeaponTemplate.WithAnimatorAiming and
Weapon.WithAnimatorAiming. On eligible legacy controllers, use the
existing native procedural mode instead of advertising unimplemented
animated ADS. No fire modes, aim speeds, gun stats or malfunctions edit.
"""
from __future__ import annotations
import json,re,hashlib
from pathlib import Path
ID=re.compile(r"^[0-9a-f]{24}$",re.I)
def key(s):return s.replace("\\","/").lstrip("/").casefold()
def strict_object(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key "+k)
        d[k]=v
    return d

def definitions(d):
    # WTT CommonLib CustomItems schema: exact id-keyed clone definitions.
    if isinstance(d,list):
        for x in d:yield from definitions(x)
    elif isinstance(d,dict):
        own=next((d.get(k) for k in ("_id","id","itemId","newItemId","tpl")
                  if isinstance(d.get(k),str) and ID.fullmatch(d[k])),None)
        if own and isinstance(d.get("overrideProperties"),dict):
            yield own,d
            return
        for k,v in d.items():
            if ID.fullmatch(k) and isinstance(v,dict):
                yield k,v
            elif k in ("items","Items","CustomItems","customItems","data") and isinstance(v,(dict,list)):
                yield from definitions(v)

def plan(root,entries):
    root=Path(root);eligible={key(e["key"]) for e in entries
                if e.get("ads_dormant") and not e.get("status","").startswith("skipped")}
    if not eligible:return [],[],0
    candidates=[];notes=[];found=set();seen_ids={};duplicates=set()
    files=sorted({p for rel in ("db/CustomItems","content/items") for p in (root/rel).rglob("*.json") if p.is_file()})
    for p in files:
        try:
            if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) or p.stat().st_size>32*1024*1024:continue
            raw=p.read_bytes();data=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=strict_object)
        except (OSError,ValueError,UnicodeError) as e:
            notes.append("REVIEW ADS template: unable to inspect "+str(p.relative_to(root))+": "+str(e));continue
        changes=[]
        for id,d in definitions(data):
            id=id.casefold()
            if id in seen_ids:duplicates.add(id)
            seen_ids[id]=p
            props=d.get("overrideProperties")
            clone=d.get("itemTplToClone")
            if not isinstance(clone,str) or not ID.fullmatch(clone) or not isinstance(props,dict):continue
            pref=props.get("Prefab")
            path=pref.get("path") if isinstance(pref,dict) else None
            if not isinstance(path,str) or key(path) not in eligible:continue
            found.add(key(path))
            aliases=[k for k in props if k.casefold()=="withanimatoraiming" and k!="WithAnimatorAiming"]
            if aliases or ("WithAnimatorAiming" in props and not isinstance(props["WithAnimatorAiming"],bool)):
                notes.append("REVIEW ADS template "+id+": ambiguous WithAnimatorAiming field; preserved.");continue
            if props.get("WithAnimatorAiming") is False:
                notes.append("CHECKED ADS template "+id+": procedural aiming already explicitly selected; preserved.");continue
            prior=props.get("WithAnimatorAiming","inherited")
            changes.append((id,props,prior,path))
        if changes:candidates.append((p,raw,data,changes))
    updates=[];count=0
    for p,raw,data,changes in candidates:
        ids=[]
        for id,props,prior,path in changes:
            if id in duplicates:
                notes.append("REVIEW ADS template "+id+": duplicate item ID, no change.");continue
            props["WithAnimatorAiming"]=False
            ids.append(id);count+=1
            notes.append("ADS TEMPLATE "+id+" | "+path+" | WithAnimatorAiming "+str(prior)+" -> False; native procedural aiming selected.")
        if ids:
            # Preserve UTF-8 BOM and newline convention. All remaining values unchanged.
            text=json.dumps(data,ensure_ascii=False,indent=2)+"\n"
            if b"\r\n" in raw:text=text.replace("\n","\r\n")
            out=text.encode("utf-8")
            if raw.startswith(b"\xef\xbb\xbf"):out=b"\xef\xbb\xbf"+out
            assert json.loads(out.decode("utf-8-sig"),object_pairs_hook=strict_object)==data
            updates.append((p.relative_to(root),hashlib.sha256(raw).hexdigest(),out,ids))
    for missing in sorted(eligible-found):
        notes.append("REVIEW ADS template: no exact supported clone definition for "+missing)
    return updates,notes,count

def apply(root,updates):
    for rel,digest,new,ids in updates:
        p=Path(root)/rel
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError("ADS item template changed during staging: "+str(rel))
        temp=p.with_name(p.name+".ads-v17-tmp")
        try:
            temp.write_bytes(new);temp.replace(p)
        finally:
            if temp.exists():temp.unlink()
