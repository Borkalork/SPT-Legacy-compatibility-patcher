"""Epic's AIO: server-code compatibility only. Never open or rewrite asset bundles."""
from pathlib import Path
import hashlib
import json
import re
import datetime

GUID = "com.epicrangetime.aio"
DLL = "epicsaio.dll"

def is_epic(root):
    root = Path(root)
    if not root.is_dir():
        return False
    if any(p.name.casefold() == DLL for p in root.iterdir()):
        return True
    # Detect incomplete or renamed extraction folders as well; fail closed.
    name = re.sub(r"[^a-z0-9]", "", root.name.casefold())
    return name.startswith(("epicsaio", "epicsallinone", "epicrangetimeepicsallinone"))

def server_dll(root):
    from installer import linked
    root = Path(root)
    matches = [p for p in root.iterdir() if p.name.casefold() == DLL]
    if len(matches) != 1 or not matches[0].is_file() or linked(matches[0]):
        raise ValueError("Expected one unlinked EpicsAIO.dll in the selected mod folder.")
    return matches[0]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def run(root, shaderfile, commonfile, outparent, *, apply=False, serverdir=None, log=print):
    """Prepare a server DLL only; never copy the mod or its bundles."""
    from managed import convert_dll, discover_targets, TARGETS
    from server_bundle import candidate_paths
    from installer import linked
    from quest_migration import atomic_bytes
    input_path=Path(root)
    root, outparent = input_path.resolve(), Path(outparent).resolve()
    if linked(input_path) or not root.is_dir() or outparent.is_relative_to(root) or any(p.name.casefold()=="mods" for p in (outparent,*outparent.parents)):
        raise ValueError("Unsafe Epic input or output folder.")
    folder = outparent / (root.name+"-EPIC-SERVER-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    r = dict(version="0.23.0", input=str(root), output=None, mode="SERVER CODE STAGE" if apply else "SERVER CODE CHECK",
             status="INCOMPLETE", compatibility_profile="epics-aio", counts={"dlls_changed":0,"processed":0,"changed_bundles":0},
             global_notes=[], dlls=[], bundles=[])
    def note(msg):
        r["global_notes"].append(msg); log(msg)
    def save():
        atomic_bytes(folder/"REPORT.json", json.dumps(r, indent=2).encode())
        lines=["EPIC'S ALL IN ONE — SPT 5.0 SERVER COMPATIBILITY",r["status"],str(root),"",
               *r["global_notes"]]
        for d in r["dlls"]:
            lines += ["",d["file"]+": "+d["status"],*d["notes"]]
        atomic_bytes(folder/"REPORT.txt", ("\n".join(lines)+"\n").encode())
    try:
        note("Epic profile: original mod GUID preserved. No asset bundles, textures, sounds, animations, client DLLs, or profile saves are inspected, copied or modified.")
        note("REVIEW: Only the SPT and CommonLib server-code compatibility migration is attempted. Epic's separate client shader component and in-game behavior are not verified. TCF may still display the upstream version.")
        dll = server_dll(root)
        paths = [Path(commonfile)] if commonfile and Path(commonfile).is_file() else []
        paths.extend(candidate_paths(root, shaderfile, commonfile, serverdir, TARGETS))
        targets = discover_targets(paths, log)
        r["target_assemblies"] = sorted(targets)
        original = dll.read_bytes()
        from epic_bool_port import repair
        migrated, api_notes = repair(original, targets)
        new, notes = convert_dll(dll, targets, False, expected_guid=GUID, strict_targets=True, source_data=migrated)
        notes = api_notes + notes
        if dll.read_bytes()!=original:raise ValueError("Server DLL changed during validation.")
        r["dlls"].append(dict(file=dll.name,status="validated server update" if new!=original else "already current",notes=notes))
        if new!=original:
            r["counts"]["dlls_changed"]=1
            if apply:
                stage=folder/"server-stage";stage.mkdir()
                backup=folder/"server-backup";backup.mkdir()
                atomic_bytes(stage/dll.name,new)
                atomic_bytes(backup/dll.name,original)
                if (stage/dll.name).read_bytes()!=new or (backup/dll.name).read_bytes()!=original:
                    raise ValueError("Server DLL staging verification failed.")
                r["file_repair"]={"path":dll.name,"before":digest(original),"after":digest(new)}
                r["output"]=str(stage)
                r["status"]="COMPLETED — SERVER DLL STAGED; REVIEW REQUIRED"
            else:r["status"]="COMPLETED — SERVER UPDATE AVAILABLE; REVIEW REQUIRED"
        else:r["status"]="COMPLETED — SERVER METADATA CURRENT; REVIEW REQUIRED"
    except Exception as e:
        r["status"]="FAILED — DO NOT INSTALL"
        note("ERROR "+str(e))
    finally:
        save()
    log(r["status"]);log("Report: "+str(folder/"REPORT.txt"))
    return r,folder

def install_staged(root, folder, report):
    """Replace only one validated DLL, after verifying original and staged hashes."""
    from installer import ensure_game_closed, linked
    from quest_migration import atomic_bytes
    root,folder=Path(root),Path(folder)
    record=report.get("file_repair")
    if not record or not report["status"].startswith("COMPLETED"):
        raise ValueError("No validated Epic server DLL was staged.")
    dll=server_dll(root)
    if dll.name!=record["path"]:raise ValueError("Unexpected Epic DLL filename.")
    stage=folder/"server-stage"/dll.name;backup=folder/"server-backup"/dll.name
    if any(linked(p) for p in (stage.parent,backup.parent,stage,backup)):raise ValueError("Linked staging files refused.")
    original=backup.read_bytes();new=stage.read_bytes()
    if digest(original)!=record["before"] or digest(new)!=record["after"] or digest(dll.read_bytes())!=record["before"]:
        raise ValueError("Epic server DLL or staging files changed; rerun patcher.")
    ensure_game_closed()
    atomic_bytes(dll,new)
    if digest(dll.read_bytes())!=record["after"]:
        atomic_bytes(dll,original)
        raise ValueError("Server DLL write verification failed; original restored.")
