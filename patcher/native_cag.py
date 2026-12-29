"""Native-first CAG 1.2 compatibility. No backport content is supplied."""
from pathlib import Path
import re
from jsonc_reader import loads
from conflicts import ids
from category_migration import candidate_paths,linked

HEX=re.compile(r"^[a-fA-F0-9]{24}$")
# These fields are actual item-template references, not slot/assort instance IDs.
TEMPLATE_FIELDS={"itemTplToClone","cloneItemId","_tpl","tpl","itemTpl","itemTemplateId"}
FILTER_FIELDS={"Filter","ExcludedFilter","filter","excludedFilter"}

def read(p):
    p=Path(p)
    if linked(p) or p.stat().st_size>256*1024*1024:raise ValueError("unsafe database file "+str(p))
    return loads(p.read_text(encoding="utf-8-sig"))

def walk(x,path=()):
    if isinstance(x,dict):
        for k,v in x.items():yield from walk(v,path+(k,))
    elif isinstance(x,list):
        for v in x:yield from walk(v,path+("[]",))
    elif isinstance(x,str):yield path,x

def audit(root,stock):
    root=Path(root).resolve()
    # Only verified actual stock item IDs, not arbitrary hex strings in data.
    native=read(stock)
    if not isinstance(native,dict) or not native or any(not isinstance(v,dict) or v.get("_id")!=k for k,v in native.items()):
        raise ValueError("invalid native items.json")
    native_ids=set(native)
    # A legacy exclusion references a handbook category, rather than an item.
    # Accept it only if the installed native handbook recognizes it.
    handbook=read(Path(stock).with_name("handbook.json"))
    categories={v["Id"] for v in handbook.get("Categories",[]) if isinstance(v,dict) and isinstance(v.get("Id"),str)}
    docs={}
    for p in sorted((root/"db").rglob("*")):
        if p.suffix.lower() not in (".json",".jsonc"):continue
        if not p.resolve().is_relative_to(root) or any(linked(q) for q in (p,*p.parents) if q.is_relative_to(root)):raise ValueError("linked CAG data file")
        docs[p]=read(p)
    own=[]
    for p,d in docs.items():
        if "CustomItems" in p.relative_to(root).parts:own.extend(ids(d))
    if not own or len(set(own))!=len(own):raise ValueError("CAG custom item definitions absent or ambiguous")
    local=set(own)
    checked=set();missing=set();category_refs=set()
    for p,d in docs.items():
        if "CustomLocales" in p.relative_to(root).parts:continue
        for path,value in walk(d):
            if not path:continue
            field=path[-1]
            if not (field in TEMPLATE_FIELDS or (field=="[]" and len(path)>1 and path[-2] in FILTER_FIELDS)):continue
            if not HEX.fullmatch(value):continue # CommonLib symbolic constants are not content IDs
            value=value.lower()
            if value in native_ids or value in local:checked.add(value)
            elif field=="[]" and path[-2] in ("ExcludedFilter","excludedFilter") and value in categories:category_refs.add(value)
            else:missing.add(value)
    if missing:raise ValueError("CAG native template references unresolved: "+", ".join(sorted(missing)[:12]))
    if not checked:raise ValueError("No verified CAG item references")
    return f"Native CAG check: {len(local)} local item definitions; {len(checked)} referenced item IDs resolved; {len(category_refs)} legacy exclusions recognized as native handbook categories. Client bundles still need game testing."

def plan(root,mods,runtime):
    paths=candidate_paths(runtime,root)
    if mods:
        # Installed SPT_Runtime/user/mods establishes the actual server root.
        mods=Path(mods)
        if mods.name.casefold()=="mods" and mods.parent.name.casefold()=="user":
            paths+=candidate_paths(mods.parent.parent)
    paths=list(dict.fromkeys(paths))
    if len(paths)!=1:raise ValueError("CAG native-only repair requires one unambiguous installed SPT items.json and handbook.json; select the actual SPT server root.")
    return audit(root,paths[0])
