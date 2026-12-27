"""SPT 5.0 legacy machine-gun item category migration.

Use the installed stock item database, never guessed Mongo IDs or forced aim
flags. The live M60 test proves the reference belongs to LmgTemplate, while
its legacy EVOLYS clones incorrectly instantiate MachineGunTemplate.
"""
from __future__ import annotations
import hashlib,json,re,os
from pathlib import Path
from ads_template import definitions,strict_object,ID

LEGACY_MG="5447bed64bdc2d97278b4568"
M60="65fb023261d5829b2d090755"
EVOLYS={"6a6cd61a8ca3e7453cc71847","6a6ce6dd8ca3e7453cc71850"}
CATEGORIES={"lmg":"LMG","lmgtemplate":"LMG","lightmachinegun":"LMG","lightmachineguns":"LMG","saw":"SAW","sawtemplate":"SAW","squadautomaticweapon":"SAW","squadautomaticweapons":"SAW"}
STOCK_M60_PREFAB="weapon_usord_m60e4_v1_762x51_container"
REFERENCE_NAME="local.wtt.previewcompat.category-reference.tsv"

def linked(p):
    return p.is_symlink() or getattr(p,"is_junction",lambda:False)()

def normalize(v):
    return re.sub(r"[^a-z0-9]","",v.casefold()) if isinstance(v,str) else ""

def candidate_paths(runtime=None,mod=None):
    # Only look inside installed server roots; never follow links, profile,
    # mod, backup or cache directories. Find versioned/relocated databases.
    roots=[]
    if runtime:
        p=Path(runtime).resolve()
        roots.append(p.parent if p.is_file() else p)
    if mod:
        p=Path(mod).resolve()
        if p.parent.name.casefold()=="mods" and p.parent.parent.name.casefold()=="user":
            roots.append(p.parent.parent.parent)
    result=[]
    excluded={"user","mods","profiles","bepinex","logs","cache","temp","backups",
              "escapeFromTarkov_Data".casefold(),"streamingassets","spt-patcher-work"}
    for r in dict.fromkeys(roots):
        if not r.is_dir() or linked(r) or r==Path(r.anchor):continue
        for root,dirs,files in os.walk(r,followlinks=False):
            here=Path(root)
            depth=len(here.relative_to(r).parts)
            dirs[:]=[x for x in dirs if depth<6 and x.casefold() not in excluded and not linked(here/x)]
            if here.name.casefold()!="templates":continue
            if not any(x.casefold() in ("database","db") for x in here.relative_to(r).parts[:-1]):continue
            for name in files:
                if name.casefold()!="items.json":continue
                file=here/name
                if not linked(file) and file.is_file() and file not in result:result.append(file)
        # Handle split game/server layouts without recursively crawling the game.
        if r.name.casefold()=="spt_runtime":
            for rel in ("SPT_Data/database/templates/items.json","database/templates/items.json","assets/database/templates/items.json"):
                file=r.parent/rel
                if file.is_file() and file not in result and not any(linked(x) for x in (file,*file.parents) if x!=r.parent and x.is_relative_to(r.parent)):
                    result.append(file)
    return sorted(result,key=lambda x:str(x).casefold())

def live_reference_path(runtime):
    if not runtime:return None
    r=Path(runtime).resolve()
    roots=[r,r.parent] if r.name.casefold()=="spt_runtime" else [r]
    for root in roots:
        for game in (root,root/"SPT_Game",root/"Game",root/"Client",root/"EFT",root/"Escape from Tarkov"):
            b=game/"BepInEx"
            p=b/"config"/REFERENCE_NAME
            asm=b/"interop"/"Assembly-CSharp.dll"
            if p.is_file() and asm.is_file() and not any(linked(x) for x in (b,p.parent,p,asm.parent,asm)):
                return p,asm
    return None

def live_catalog(reference):
    p,asm=reference
    if p.stat().st_size>4096:raise ValueError("oversized local runtime reference")
    fields=p.read_text(encoding="utf-8-sig").strip().split("\t")
    if len(fields)!=7 or fields[0]!="WTT-CATEGORY-V1":raise ValueError("invalid runtime reference format")
    _,fingerprint,item,parent,template_type,prefab,node_type=fields
    if item!=M60 or not ID.fullmatch(parent) or parent==LEGACY_MG or template_type!="EFT.InventoryLogic.LmgTemplate" or node_type.casefold()!="node":
        raise ValueError("invalid stock M60 reference identity/type/parent")
    if Path(prefab.replace("\\","/")).stem.casefold()!=STOCK_M60_PREFAB:raise ValueError("incorrect stock M60 prefab")
    with asm.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    if actual!=fingerprint:raise ValueError("runtime reference is from another game build")
    return {M60:(parent,"LMG")}

def stock_catalog(path):
    p=Path(path)
    if p.stat().st_size>256*1024*1024:raise ValueError("stock database unexpectedly large")
    doc=json.loads(p.read_text(encoding="utf-8-sig"),object_pairs_hook=strict_object)
    if isinstance(doc,dict) and isinstance(doc.get("items"),(dict,list)):doc=doc["items"]
    if isinstance(doc,list):
        if not all(isinstance(x,dict) and isinstance(x.get("_id"),str) for x in doc):raise ValueError("invalid stock item list")
        indexed={x["_id"]:x for x in doc}
        if len(indexed)!=len(doc):raise ValueError("duplicate stock IDs")
        doc=indexed
    if not isinstance(doc,dict):raise ValueError("expected ID-keyed stock items.json")
    # Stock database uses ID-keyed items; preserve exact case of IDs for writing.
    # Restrict target node ids to real entries present in the user's database.
    def category(parent):
        if not isinstance(parent,str) or not ID.fullmatch(parent) or parent==LEGACY_MG:return None
        node=doc.get(parent)
        if not isinstance(node,dict) or node.get("_id")!=parent or node.get("_type")!="Node":return None
        return CATEGORIES.get(normalize(node.get("_name")))
    m60=doc.get(M60)
    if not isinstance(m60,dict) or m60.get("_id")!=M60 or m60.get("_type")!="Item":
        raise ValueError("stock M60 item missing")
    parent=m60.get("_parent")
    if not isinstance(parent,str) or not ID.fullmatch(parent) or parent==LEGACY_MG:
        raise ValueError("stock M60 does not have a distinct current category")
    node=doc.get(parent)
    if not isinstance(node,dict) or node.get("_id")!=parent or node.get("_type")!="Node":
        raise ValueError("stock M60 parent is not a stock category node")
    # The actual supplied client log proves the exact stock M60 is an LmgTemplate.
    # If an installation names the node differently, verify the actual native
    # stock prefab too rather than guessing an ID or requiring an English label.
    if category(parent)=="SAW":raise ValueError("stock M60 is in a conflicting SAW node")
    if category(parent)!="LMG":
        props=m60.get("_props")
        prefab=props.get("Prefab") if isinstance(props,dict) else None
        path=prefab.get("path","") if isinstance(prefab,dict) else ""
        if not isinstance(path,str) or Path(path.replace("\\","/")).stem.casefold()!=STOCK_M60_PREFAB:
            raise ValueError("unrecognized stock M60 category name and mismatched prefab")
    m60_parent=parent
    # The old category remains the umbrella or obsolete category. No other
    # category can be rewritten by this migration.
    cats={}
    for k,v in doc.items():
        if not ID.fullmatch(k) or not isinstance(v,dict) or v.get("_id")!=k or v.get("_type")!="Item":continue
        p=v.get("_parent")
        c="LMG" if p==m60_parent else category(p)
        props=v.get("_props")
        if c and isinstance(props,dict) and isinstance(props.get("Prefab"),dict):
            cats[k.casefold()]=(p,c)
    if M60 not in cats:raise ValueError("stock M60 item fields incomplete")
    return cats

def catalog(paths,reference=None):
    valid=[];notes=[]
    for p in paths:
        try:valid.append((p,stock_catalog(p)))
        except (OSError,ValueError,UnicodeError) as ex:
            notes.append("REVIEW category reference "+str(p)+": "+str(ex))
    live={}
    if reference:
        try:live=live_catalog(reference)
        except (OSError,ValueError,UnicodeError) as ex:notes.append("REVIEW runtime category reference: "+str(ex))
    if valid:
        first=valid[0][1]
        if any(c!=first for _,c in valid[1:]):
            return {},notes+["REVIEW category migration: local stock databases disagree; no change."]
        if live and first[M60]!=live[M60]:
            return {},notes+["REVIEW category migration: stock file and loaded client disagree; no change."]
        notes.append("Verified SPT 5.0 LMG/SAW clone parents in "+str(valid[0][0])+"; M60 -> "+first[M60][0]+" (LMG).")
        return first,notes
    if live:
        return live,notes+["Verified actual loaded SPT 5.0 M60 LmgTemplate parent from local game: "+live[M60][0]+"."]
    return {},notes+["REVIEW category migration: no verified installed stock item catalog or live reference. No category ID guessed. V26 can capture the M60 category on the next game start; rerun Repair & install all."]

def plan(root,stock,manifest_keys):
    root=Path(root); root_real=root.resolve()
    keys={k.replace("\\","/").casefold() for k in manifest_keys}
    records=[];seen=set();dupes=set();notes=[];candidates=0
    for rel in ("db/CustomItems","content/items"):
        for p in sorted((root/rel).rglob("*.json")):
            try:
                if linked(p) or not p.resolve().is_relative_to(root_real) or p.stat().st_size>32*1024*1024:continue
                raw=p.read_bytes()
                d=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=strict_object)
            except (OSError,ValueError,UnicodeError) as ex:
                notes.append("REVIEW category migration: "+str(p.relative_to(root))+": "+str(ex));continue
            changes=[]
            for id,item in definitions(d):
                id=id.casefold()
                if id in seen:dupes.add(id)
                seen.add(id)
                clone=item.get("itemTplToClone")
                props=item.get("overrideProperties")
                parent=item.get("parentId")
                if not isinstance(clone,str) or not ID.fullmatch(clone) or not isinstance(props,dict):continue
                clone=clone.casefold()
                dest=stock.get(clone)
                # Only exact old machine-gun parents, never an unrelated mod
                # category intentionally chosen by its author.
                if parent!=LEGACY_MG:
                    if dest and parent==dest[0] and id in EVOLYS:
                        notes.append("CHECKED ITEM CATEGORY "+id+": already "+dest[1]+" ("+parent+").")
                    continue
                candidates+=1
                pref=props.get("Prefab")
                path=pref.get("path") if isinstance(pref,dict) else None
                if not isinstance(path,str) or path.replace("\\","/").casefold() not in keys:
                    notes.append("REVIEW ITEM CATEGORY "+id+": no exact mod manifest prefab; preserved.");continue
                if not dest:
                    notes.append("REVIEW ITEM CATEGORY "+id+": no verified stock LMG/SAW clone parent; preserved.");continue
                if any(k.casefold() in ("_parent","parentid") for k in props) or any(k.casefold()=="parentid" and k!="parentId" for k in item):
                    notes.append("REVIEW ITEM CATEGORY "+id+": conflicting parent override; preserved.");continue
                changes.append((id,item,clone,dest,path))
            if changes:records.append((p,raw,d,changes))
    updates=[];count=0
    for p,raw,d,changes in records:
        ids=[]
        for id,item,clone,(parent,category),path in changes:
            if id in dupes:
                notes.append("REVIEW ITEM CATEGORY "+id+": duplicate ID in mod; preserved.");continue
            item["parentId"]=parent
            ids.append(id);count+=1
            notes.append("ITEM CATEGORY MIGRATION "+id+" | "+path+" | "+LEGACY_MG+" -> "+parent+
                         " ("+category+"; verified local stock clone "+clone+")")
        if ids:
            out=json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
            if b"\r\n" in raw:out=out.replace("\n","\r\n")
            new=out.encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8")
            assert json.loads(new.decode("utf-8-sig"),object_pairs_hook=strict_object)==d
            updates.append((p.relative_to(root),hashlib.sha256(raw).hexdigest(),new,ids))
    return updates,notes,count,candidates

def apply(root,updates):
    for rel,digest,new,ids in updates:
        p=Path(root)/rel
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError("Item category changed during staging: "+str(rel))
        tmp=p.with_name(p.name+".category-v21-tmp")
        try:tmp.write_bytes(new);tmp.replace(p)
        finally:
            if tmp.exists():tmp.unlink()
