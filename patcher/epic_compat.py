"""Epic AIO: server/quest repair and the verified, narrow optic migration."""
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

def run(root, shaderfile, commonfile, outparent, *, apply=False, serverdir=None, log=print, optics=False):
    """Prepare server/quest changes and optional verified scope/magnifier/manifest changes."""
    from managed import convert_dll, discover_targets, TARGETS
    from server_bundle import candidate_paths
    from installer import linked
    from quest_migration import atomic_bytes, plan as quest_plan, Change, checked_path
    input_path=Path(root)
    root, outparent = input_path.resolve(), Path(outparent).resolve()
    if linked(input_path) or not root.is_dir() or outparent.is_relative_to(root) or any(p.name.casefold()=="mods" for p in (outparent,*outparent.parents)):
        raise ValueError("Unsafe Epic input or output folder.")
    folder = outparent / (root.name+"-EPIC-SERVER-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    r = dict(version="0.43.0", input=str(root), output=None, mode="SERVER AND QUEST STAGE" if apply else "SERVER AND QUEST CHECK",
             status="INCOMPLETE", compatibility_profile="epics-aio", counts={"dlls_changed":0,"processed":0,"changed_bundles":0},
             global_notes=[], dlls=[], bundles=[])
    def note(msg):
        r["global_notes"].append(msg); log(msg)
    def save():
        atomic_bytes(folder/"REPORT.json", json.dumps(r, indent=2).encode())
        lines=["EPIC'S ALL IN ONE — SPT 5.0 COMPATIBILITY",r["status"],str(root),"",
               *r["global_notes"]]
        for d in r["dlls"]:
            lines += ["",d["file"]+": "+d["status"],*d["notes"]]
        q = r.get("quest_migration", {})
        if q:
            lines += ["", f"Custom quest files checked: {q['files_checked']}; quests checked: {q['quests_checked']}; fields to add: {q['fields_to_add']}"]
            for f in q["files"]:
                for c in f["changes"]:
                    lines.append(f"{f['path']} | {c['id']} | add: " + ", ".join(c["added_fields"]))
            lines.extend("REVIEW " + e for e in q["errors"])
        atomic_bytes(folder/"REPORT.txt", ("\n".join(lines)+"\n").encode())
    try:
        note("Epic profile: original mod GUID preserved. Original client DLLs, sounds, quest content, unrelated bundles and profile saves are not modified.")
        note("REVIEW: Server/quest compatibility and, in full mode only, content-detected verified optic graph and shader migration. Epic's separate client component and live behavior are not verified. TCF may still display the upstream version.")
        dll = server_dll(root)
        paths = [Path(commonfile)] if commonfile and Path(commonfile).is_file() else []
        paths.extend(candidate_paths(root, shaderfile, commonfile, serverdir, TARGETS,log=note))
        targets = discover_targets(paths, note)
        r["target_assemblies"] = sorted(targets)
        original = dll.read_bytes()
        from epic_bool_port import repair
        migrated, api_notes = repair(original, targets)
        new, notes = convert_dll(dll, targets, False, expected_guid=GUID, strict_targets=True, source_data=migrated)
        notes = api_notes + notes
        if dll.read_bytes()!=original:raise ValueError("Server DLL changed during validation.")
        r["dlls"].append(dict(file=dll.name,status="validated server update" if new!=original else "already current",notes=notes))
        pending=[]
        if new!=original:
            pending.append(Change(Path(dll.name),original,new,[]))
            r["counts"]["dlls_changed"]=1
        quest_changes, qinfo = quest_plan(root, localized_required=True, quest_dirs_only=True)
        r["quest_migration"] = qinfo
        r["counts"].update(quest_fields_to_add=qinfo["fields_to_add"], quest_files_changed=qinfo["files_to_change"], quests_checked=qinfo["quests_checked"])
        if qinfo["errors"]:
            raise ValueError("Epic quest schema requires review: "+"; ".join(qinfo["errors"]))
        if qinfo["found"]:
            note(f"Quest schema: {qinfo['quests_checked']} quests checked; {qinfo['fields_to_add']} missing fields across {qinfo['files_to_change']} files.")
            if qinfo["fields_to_add"]:
                note("Missing message fields use the stock SPT quest-ID localization-key format. Existing translations and quest content remain unchanged; untranslated keys may display as text.")
        pending.extend(quest_changes)
        if optics:
            from magnifier_migrate import plan_epic
            optic_notes=[]
            try:
                optic_changes,optic_count=plan_epic(root,shaderfile,optic_notes,r["bundles"])
                pending.extend(optic_changes)
                r["counts"].update(optic_repairs=optic_count,changed_bundles=optic_count)
                r["epic_optics"]=True
            except Exception as ex:
                optic_notes.append("REVIEW Epic optic stage not applied: "+str(ex))
            for message in optic_notes:note(message)
        if pending:
            if apply:
                stage=folder/"server-stage";stage.mkdir()
                backup=folder/"server-backup";backup.mkdir()
                records=[]
                for change in pending:
                    rel=change.relative
                    live=checked_path(root,rel)
                    if live.read_bytes()!=change.before:raise ValueError(f"{rel}: source changed during validation")
                    dest=checked_path(stage,rel);saved=checked_path(backup,rel)
                    dest.parent.mkdir(parents=True,exist_ok=True);saved.parent.mkdir(parents=True,exist_ok=True)
                    atomic_bytes(dest,change.after);atomic_bytes(saved,change.before)
                    if dest.read_bytes()!=change.after or saved.read_bytes()!=change.before:
                        raise ValueError(f"{rel}: staging verification failed")
                    records.append({"path":rel.as_posix(),"before":digest(change.before),"after":digest(change.after)})
                r["file_repairs"]=records
                # Retain the V23 single-DLL journal field for old tooling.
                if new!=original:r["file_repair"]=records[0]
                r["output"]=str(stage)
                r["status"]="COMPLETED — EPIC FILES STAGED; REVIEW REQUIRED"
            else:r["status"]="COMPLETED — EPIC UPDATE AVAILABLE; REVIEW REQUIRED"
        else:r["status"]="COMPLETED — EPIC FILES CURRENT; REVIEW REQUIRED"
    except Exception as e:
        r["status"]="FAILED — DO NOT INSTALL"
        note("ERROR "+str(e))
    finally:
        save()
    log(r["status"]);log("Report: "+str(folder/"REPORT.txt"))
    return r,folder

def install_staged(root, folder, report):
    """Apply the validated DLL, quest and/or narrowly scoped optic files as one transaction."""
    from installer import ensure_game_closed, linked
    from quest_migration import checked_path, Change, apply, epic_quest_path
    root,folder=Path(root),Path(folder)
    records=report.get("file_repairs") or ([report["file_repair"]] if report.get("file_repair") else [])
    if not records or not report["status"].startswith("COMPLETED"):
        raise ValueError("No validated Epic server or quest files were staged.")
    from magnifier_migrate import epic_asset_path
    dll=server_dll(root)
    stage=folder/"server-stage";backup=folder/"server-backup"
    if any(linked(p) for p in (root,folder,stage,backup)):
        raise ValueError("Linked staging paths refused.")
    changes=[];seen=set()
    for record in records:
        rel=Path(record["path"])
        if rel in seen or not (rel==Path(dll.name) or epic_quest_path(rel) or (report.get("epic_optics") and epic_asset_path(rel))):
            raise ValueError("Unexpected or duplicate Epic repair path: "+str(rel))
        seen.add(rel)
        live=checked_path(root,rel);saved=checked_path(backup,rel);staged=checked_path(stage,rel)
        original=saved.read_bytes();new=staged.read_bytes()
        if digest(original)!=record["before"] or digest(new)!=record["after"] or digest(live.read_bytes())!=record["before"]:
            raise ValueError(f"{rel}: source or staging files changed; rerun patcher.")
        changes.append(Change(rel,original,new,[]))
    ensure_game_closed()
    apply(root,changes)
