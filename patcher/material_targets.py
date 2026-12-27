"""Collect data-only runtime targets. Never open third-party asset bundles."""
import json
from pathlib import Path
from installer import linked

def gather(mods, rows, models):
    from runtime_preview import definitions, prefab, normal_key
    names = set()
    bundle_keys = set()
    ids = set()
    details = []
    for row in rows:
        if not row.get("status","").startswith(("INSTALLED","UNCHANGED","COMPLETED")):
            continue
        mod = Path(mods)/row["name"]
        manifest = mod/"bundles.json"
        if not manifest.is_file() or linked(mod) or linked(manifest):
            continue
        try:
            raw = json.loads(manifest.read_text(encoding="utf-8-sig"))
            keys = set()
            for entry in raw.get("manifest",[]):
                k = entry.get("key")
                if not isinstance(k,str): continue
                k = normal_key(k)
                if ".." in k.split("/") or not k.endswith(".bundle"): continue
                # Exact file basenames, never wildcard matching or arbitrary game materials.
                stem = Path(k).stem
                if len(stem)<5 or any(c in stem for c in "\r\n\t"): continue
                keys.add(k)
            local_names = {Path(k).stem for k in keys}
            local_ids = set()
            for rel in ("db/CustomItems","content/items"):
                d = mod/rel
                if not d.is_dir() or linked(d): continue
                for f in d.rglob("*.json"):
                    if linked(f) or not f.resolve().is_relative_to(mod.resolve()) or f.stat().st_size>20*1024*1024: continue
                    try:
                        for i,v in definitions(json.loads(f.read_text(encoding="utf-8-sig"))):
                            if prefab(v) in keys: local_ids.add(i)
                    except (OSError,ValueError,TypeError): continue
            bundle_keys.update(keys)
            names.update(local_names)
            ids.update(local_ids)
            details.append({"mod":mod.name,"manifest_bundle_names":len(local_names),"custom_item_ids":len(local_ids)})
        except (OSError,ValueError,TypeError,AttributeError):
            continue
    for m in models:
        for k in ("container","model"):
            if m.get(k): names.add(m[k].casefold())
    return sorted(names),sorted(ids),sorted(bundle_keys),details

def lines(names,ids,keys):
    return ["P\t"+n for n in names]+["S\t"+i for i in ids]+["K\t"+k for k in keys]
