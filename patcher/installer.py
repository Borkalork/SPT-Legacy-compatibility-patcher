"""Local, opt-in installation discovery, staged repair and reversible deployment.
No game data or server executable is written. No executable is launched.
"""
from __future__ import annotations
import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path

SHADER_REL = Path("EscapeFromTarkov_Data") / "StreamingAssets" / "Windows" / "shaders"
COMMON_NAME = "WTT-ServerCommonLib.dll"
WORK_NAME = "SPT-Patcher-Work"
BACKUP_NAME = "SPT-Patcher-Backups"
PLAN_NAME = "INSTALL-PLAN.json"
class SafetyError(ValueError): pass

def stamp():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")

def resolved(p):
    return Path(p).expanduser().resolve()

def linked(p):
    return p.is_symlink() or getattr(p, "is_junction", lambda: False)()

def children(p):
    try:
        return sorted((q for q in p.iterdir() if q.is_dir() and not linked(q)), key=lambda q: q.name.casefold())
    except OSError:
        return []

def inside(p, parent):
    return resolved(p).is_relative_to(resolved(parent))

def write_json(p, data):
    p = Path(p)
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink()

@dataclass(frozen=True)
class Installation:
    root: Path
    runtime: Path
    mods: Path
    shaders: Path | None
    commonlib: Path | None
    @property
    def work(self): return self.mods.parent / WORK_NAME
    @property
    def backups(self): return self.mods.parent / BACKUP_NAME

def locate_common(mods):
    # Only installed, named library DLLs; never select a file from a backup.
    first = mods / "WTT-ServerCommonLib" / COMMON_NAME
    candidates = [first] if first.is_file() and not linked(first.parent) and not linked(first) else []
    for folder in children(mods):
        if "commonlib" not in folder.name.casefold():
            continue
        for parent in [folder, *children(folder)]:
            f = parent / COMMON_NAME
            if f.is_file() and not linked(f) and f not in candidates:
                candidates.append(f)
    # Prefer an actual v4 assembly when more than one is present.
    if len(candidates) == 1:
        return candidates[0]
    if candidates:
        try:
            from managed import discover_targets
            for f in candidates:
                if "WTT-ServerCommonLib" in discover_targets([f]):
                    return f
        except Exception:
            pass
    return candidates[0] if len(candidates) == 1 else None

def probe(path):
    """Recognize flat SPT and split SPT_Runtime installs from a root, mod or shader path."""
    if not path:
        return []
    p = resolved(path)
    if p.is_file(): p = p.parent
    bases = [p, *list(p.parents)[:5]]
    found = {}
    for base in bases:
        for runtime in (base / "SPT_Runtime", base):
            mods = runtime / "user" / "mods"
            if not mods.is_dir() or linked(mods) or linked(runtime) or linked(runtime/"user"):
                continue
            runtime, mods = runtime.resolve(), mods.resolve()
            root = runtime.parent if runtime.name.casefold() == "spt_runtime" else runtime
            # Avoid guessing across entire drives. A game may be beside or inside Runtime.
            game_roots = [root, runtime, root/"Game", root/"SPT_Game", root/"Client", root/"Escape from Tarkov", root/"EFT", root/"SPT"]
            shaders = next((g/SHADER_REL for g in game_roots if (g/SHADER_REL).is_file()), None)
            candidate = Installation(root, runtime, mods, shaders, locate_common(mods))
            # A mod-only archive also has this layout, so full install readiness is separate.
            found.setdefault(str(mods).casefold(), candidate)
    return list(found.values())

def fixed_drives():
    if os.name != "nt": return []
    import ctypes
    try:
        return [Path(p) for p in os.listdrives() if ctypes.windll.kernel32.GetDriveTypeW(str(p)) == 3]
    except (AttributeError, OSError):
        return []

def discover(hints=(), drives=None):
    """Bounded search of remembered/nearby roots, then fixed-drive top-level folders."""
    seeds = [Path(p) for p in hints if p]
    if os.environ.get("SPT_PATCHER_PORTABLE")=="1" and os.environ.get("SPT_PATCHER_LAUNCH_DIR"):
        seeds.append(Path(os.environ["SPT_PATCHER_LAUNCH_DIR"]))
    seeds.extend((Path.cwd(), Path(__file__).parent, Path.home()/"Games", Path.home()/"Documents", Path.home()/"Desktop"))
    disks = fixed_drives() if drives is None else [Path(p) for p in drives]
    for disk in disks:
        seeds.append(disk)
        # Known past layout is found naturally via first-level enumeration, not hardcoded.
        seeds.extend(children(disk)[:160])
        for folder in ("Games", "Gaming", "SPT", "Tarkov", "SteamLibrary", "Program Files", "Program Files (x86)"):
            seeds.extend(children(disk/folder)[:100])
    out = {}
    seen = set()
    for p in seeds:
        try:
            k = str(resolved(p)).casefold()
            if k in seen: continue
            seen.add(k)
            for i in probe(p):
                key = str(i.mods).casefold()
                if key not in out or (i.shaders and not out[key].shaders):
                    out[key] = i
        except (OSError, ValueError):
            continue
    # Real game files weigh more than partial installs or freshly extracted zip trees.
    return sorted(out.values(), key=lambda x: (not bool(x.shaders), not bool(x.commonlib), str(x.root).casefold()))

def mod_summary(path):
    p = resolved(path)
    if not p.is_dir() or linked(Path(path)):
        return "Not a regular mod directory"
    from epic_compat import is_epic
    if is_epic(p):return "Epic AIO — server, quest and verified magnifier compatibility"
    if not (p/"bundles.json").is_file() or not (p/"bundles").is_dir():
        return "Unsupported layout"
    if not any(f.is_file() and not linked(f) for f in p.glob("*.dll")):
        return "No server DLL"
    try:
        d = json.loads((p/"bundles.json").read_text(encoding="utf-8-sig"))
        entries = d.get("manifest")
        if not isinstance(entries, list) or not entries:
            return "Invalid manifest"
        return f"{len(entries):,} bundles"
    except (OSError, ValueError, AttributeError):
        return "Unreadable manifest"

def eligible(path):
    info=mod_summary(path)
    return info.endswith(" bundles") or info=="Epic AIO — server, quest and verified magnifier compatibility"

def quest_only_candidate(path):
    """A standalone recognized quest directory, not a missing/incomplete bundle pack."""
    p=Path(path)
    if not p.is_dir() or linked(p) or "commonlib" in p.name.casefold():
        return False
    from epic_compat import is_epic
    if is_epic(p):return False
    if (p/"bundles.json").exists() or (p/"bundles").exists() or linked(p/"bundles.json") or linked(p/"bundles"):
        return False
    return (p/"db"/"CustomQuests").is_dir() and not linked(p/"db") and not linked(p/"db"/"CustomQuests")

def installed_inventory(installation):
    """Return eligible immediate children and explicit reasons for skipped folders."""
    supported, skipped = [], []
    for p in sorted(installation.mods.iterdir(), key=lambda q: q.name.casefold()):
        if linked(p):
            skipped.append((p, "Linked path; not followed"))
        elif p.is_dir():
            if "commonlib" in p.name.casefold():
                skipped.append((p, "CommonLib dependency; left unchanged"))
                continue
            info = mod_summary(p)
            if info.endswith(" bundles") or info=="Epic AIO — server, quest and verified magnifier compatibility":
                supported.append((p, info))
            elif quest_only_candidate(p):
                supported.append((p, "Quest JSON only"))
            else:
                skipped.append((p, info))
    return supported, skipped

def installed_mods(installation):
    return installed_inventory(installation)[0]

def settings_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()/".config"))) / "SPT-WTT-Patcher" / "settings.json"
def load_settings():
    try:
        return json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
def save_settings(d):
    try:
        p = settings_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        write_json(p, d)
    except OSError:
        pass

def blocking_processes():
    """Best-effort, read-only check. Never terminate programs."""
    if os.name != "nt": return []
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=8,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if out.returncode: return ["Process check unavailable"]
        result = []
        for row in csv.reader(out.stdout.splitlines()):
            if not row: continue
            name = row[0].casefold()
            if (name.startswith(("escapefromtarkov", "spt.server", "sptarkov.server", "spt-server", "aki.server", "tcf", "tarkovcommunityframework"))
                or name in ("spt.launcher.exe", "sptlauncher.exe", "spt.runtime.exe", "server.exe")):
                result.append(row[0])
        return sorted(set(result))
    except (OSError, subprocess.SubprocessError):
        return ["Process check unavailable"]

def ensure_game_closed():
    active = [p for p in blocking_processes() if p != "Process check unavailable"]
    if active:
        raise SafetyError("Close these programs first: " + ", ".join(active))

def tree_snapshot(root, hashes=False):
    """Record paths, sizes and mtimes; with hashes also verify content for cross-volume copies."""
    root = Path(root)
    if not root.is_dir() or linked(root):
        raise SafetyError(f"Not a regular directory: {root}")
    root = root.resolve()
    entries = {}
    for parent, dirs, files in os.walk(root, followlinks=False):
        parent = Path(parent)
        for name in sorted(dirs + files):
            p = parent/name
            if linked(p):
                raise SafetyError(f"Links/junctions are not supported: {p}")
            rel = p.relative_to(root).as_posix()
            if p.is_dir():
                entries[rel] = ["dir"]
                continue
            if not p.is_file():
                raise SafetyError(f"Not a regular file: {p}")
            s = p.stat()
            v = ["file", s.st_size, s.st_mtime_ns]
            if hashes:
                with p.open("rb") as f:
                    v.append(hashlib.file_digest(f, "sha256").hexdigest())
                s2 = p.stat()
                if (s2.st_size, s2.st_mtime_ns) != (s.st_size, s.st_mtime_ns):
                    raise SafetyError(f"File changed while verifying: {p}")
            entries[rel] = v
    return entries

def snapshot_equal(a, b, *, content=False):
    if a.keys() != b.keys(): return False
    if not content: return a == b
    return all((v[0], v[1], v[-1]) == (b[k][0], b[k][1], b[k][-1]) if v[0] == "file" and b[k][0] == "file" else v==b[k] for k,v in a.items())

def require_outside(out, installation, sources=()):
    out = resolved(out)
    if out == installation.mods or inside(out, installation.mods) or any(p.name.casefold() == "mods" for p in [out, *out.parents]):
        raise SafetyError("Work/backup folders must be outside live user/mods.")
    if any(inside(out, p) or inside(p, out) for p in sources):
        # A broad work folder could include the source; reject to avoid accidental nested copies.
        raise SafetyError("Work folder overlaps a selected mod folder.")
    return out

def write_plan(folder, installation, source, source_state, report, result):
    """A completed, explicitly installable copy; nothing is moved here."""
    folder, source = resolved(folder), resolved(source)
    if not report.get("status", "").startswith("COMPLETED"):
        raise SafetyError("Repair did not complete; there is no installable result.")
    prepared = resolved(report["output"])
    if prepared.parent != folder or prepared.name != source.name or not prepared.is_dir():
        raise SafetyError("Unexpected repair output directory.")
    if tree_snapshot(source) != source_state:
        raise SafetyError("The source changed during repair. Close the game and prepare again.")
    dest = installation.mods/source.name
    if dest.exists() and resolved(dest) != source:
        # Replacing unrelated existing same-name packages without the user choosing them is unsafe.
        raise SafetyError("A same-name installed mod already exists. Select that installed mod to repair it.")
    plan = {"version": 1, "source": str(source), "prepared": str(prepared), "mods": str(installation.mods),
            "destination": str(dest), "status": report["status"], "report": str(folder/"REPORT.txt"),
            "source_snapshot": source_state, "prepared_snapshot": tree_snapshot(prepared),
            "original_exists": dest.is_dir(), "created": stamp(), "state": "ready"}
    write_json(folder/PLAN_NAME, plan)
    return folder/PLAN_NAME

def read_plan(path, installation):
    path = resolved(path)
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("version") != 1 or d.get("state") != "ready" or d.get("mods") != str(installation.mods):
        raise SafetyError("This repair plan is not ready or belongs to another SPT installation.")
    source, prepared, dest = (Path(d[k]) for k in ("source", "prepared", "destination"))
    if prepared.parent != path.parent or prepared.name != source.name or dest != installation.mods/source.name:
        raise SafetyError("Unexpected source or destination in repair plan.")
    if inside(prepared, installation.mods) or resolved(prepared) != prepared or resolved(dest) != dest:
        raise SafetyError("Repair plan contains an unsafe path.")
    if not str(d.get("status","")).startswith("COMPLETED"):
        raise SafetyError("Repair did not complete.")
    if not snapshot_equal(tree_snapshot(source), d["source_snapshot"]):
        raise SafetyError("Original mod changed since repair; prepare again.")
    if not snapshot_equal(tree_snapshot(prepared), d["prepared_snapshot"]):
        raise SafetyError("Prepared mod changed since repair; prepare again.")
    if d["original_exists"] and source != dest:
        raise SafetyError("This plan does not refer to the existing installation.")
    if dest.exists() != d["original_exists"]:
        raise SafetyError("Installed folder appeared or disappeared after preparation.")
    return d

def backups_root(installation):
    root = installation.backups
    if linked(root) or root.exists() and not root.is_dir() or inside(root, installation.mods):
        raise SafetyError("Backup folder is unsafe.")
    root.mkdir(parents=True, exist_ok=True)
    return root

def journal_update(folder, data, state, **extra):
    data.update(state=state, **extra)
    write_json(folder/"BACKUP.json", data)

def deploy(plan_path, installation, log=print):
    """Move original folder out of live mods, then move verified staged folder in.
    Store an undo journal on the same filesystem as the installed mod.
    """
    ensure_game_closed()
    d = read_plan(plan_path, installation)
    source, prepared, dest = (Path(d[k]) for k in ("source", "prepared", "destination"))
    root = backups_root(installation)
    tx = root/(source.name+"-"+stamp())
    tx.mkdir()
    original, incoming = tx/"original", tx/"incoming"
    j = {"version": 1, "name": source.name, "mods": str(installation.mods), "destination": str(dest),
         "original_exists": d["original_exists"], "plan": str(plan_path), "created": stamp()}
    journal_update(tx,j,"preparing")
    did_install = False
    try:
        # If possible move the already-prepared folder, avoiding another multi-GB copy.
        if prepared.stat().st_dev == tx.stat().st_dev:
            log("Moving verified staged copy onto the install filesystem")
            os.replace(prepared, incoming)
        else:
            need = sum(v[1] for v in d["prepared_snapshot"].values() if v[0] == "file")
            if shutil.disk_usage(tx).free < need+64*1024*1024:
                raise SafetyError("Insufficient space to stage on the game drive.")
            log("Copying staged mod to the game drive and verifying file hashes")
            shutil.copytree(prepared, incoming)
            if not snapshot_equal(tree_snapshot(prepared, True), tree_snapshot(incoming, True), content=True):
                raise SafetyError("Cross-drive copy verification failed.")
        if not snapshot_equal(tree_snapshot(incoming), d["prepared_snapshot"]):
            # copy2 can round timestamps on a different filesystem; content hash verified above.
            if not prepared.exists():
                raise SafetyError("Staged folder changed before installation.")
        ensure_game_closed()
        if d["original_exists"]:
            if tree_snapshot(dest) != d["source_snapshot"]:
                raise SafetyError("Installed folder changed during staging.")
            os.replace(dest, original)
        journal_update(tx,j,"backup_saved")
        if dest.exists():
            raise SafetyError("Target unexpectedly appeared; not overwriting it.")
        try:
            os.replace(incoming, dest)
            did_install = True
        except OSError:
            if original.exists() and not dest.exists(): os.replace(original, dest)
            raise
        journal_update(tx,j,"installed", installed_snapshot=tree_snapshot(dest))
        # Once installed, plan cannot silently run twice.
        d["state"] = "installed"; d["backup"] = str(tx)
        try: write_json(Path(plan_path),d)
        except OSError: log("Installed; plan update failed, backup journal contains recovery information.")
        log(f"Installed {dest.name}. Backup journal: {tx}")
        return tx
    except Exception as e:
        # Preserve any incoming/prepared files; if missing live original, restore it.
        if original.exists() and not dest.exists():
            try: os.replace(original,dest)
            except OSError:
                journal_update(tx,j,"recovery_needed",error=str(e))
                raise SafetyError(f"Restore original manually from {original}. {e}") from e
        if incoming.exists() and not prepared.exists():
            try: os.replace(incoming,prepared)
            except OSError: pass
        # If a failure occurs after the new folder was installed, retain the journal as recoverable.
        state = "installed" if did_install else "failed"
        journal_update(tx,j,state,error=str(e))
        raise

def register_file_backup(installation, source, folder, report, mode):
    """Index in-place animation/quest backups so the same Restore button can undo them."""
    source,folder=resolved(source),resolved(folder)
    if source.parent!=installation.mods:
        return None  # External source stays backed up in its own report directory.
    records=[]
    if mode=="animations":
        base=folder/"animation-backup"
        for b in report.get("bundles",[]):
            if b.get("status")=="repaired; backup saved":
                records.append({"path":"bundles/"+b["key"],"before":b["original_sha256"],"after":b["converted_sha256"]})
    elif mode=="quests":
        base=folder/"quest-backup"
        for f in report.get("quest_migration",{}).get("files",[]):
            if f.get("changes"):
                records.append({"path":f["path"],"before":f["original_sha256"],"after":f["patched_sha256"]})
    elif mode in ("epic-server","epic-server-data"):
        base=folder/"server-backup"
        if mode=="epic-server-data":
            records.extend(report.get("file_repairs",[]))
        elif report.get("file_repair"):
            records.append(report["file_repair"])
    if not records or not base.is_dir():return None
    if inside(base,installation.mods):raise SafetyError("File backup cannot be inside live mods.")
    tx=backups_root(installation)/(source.name+"-"+mode+"-"+stamp());tx.mkdir()
    j={"version":1,"kind":"file_repair","name":source.name,"mods":str(installation.mods),"destination":str(source),
       "original_exists":True,"created":stamp(),"mode":mode,"backup_base":str(base),"files":records}
    journal_update(tx,j,"installed")
    return tx

def undo_file_repair(installation, folder, j, log):
    from quest_migration import checked_path, atomic_bytes
    dest=installation.mods/j["name"]
    base=resolved(j["backup_base"])
    if inside(base,installation.mods):raise SafetyError("Unsafe file backup folder.")
    if not base.is_dir() or linked(base):raise SafetyError("Original backup files are missing.")
    entries=[];seen=set()
    def digest(p):
        with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    def atomic_copy(src,dst):
        # Stream multi-gigabyte animation packs one bundle at a time.
        import tempfile
        fd,tmp=tempfile.mkstemp(prefix=".wtt-restore-",suffix=".tmp",dir=dst.parent)
        os.close(fd);tmp=Path(tmp)
        try:
            shutil.copy2(src,tmp)
            if digest(tmp)!=digest(src):raise SafetyError("Restore staging verification failed.")
            os.replace(tmp,dst)
        finally:
            if tmp.exists():tmp.unlink()
    # Verify all originals and current repaired hashes before any write.
    for record in j["files"]:
        rel=Path(record["path"])
        if rel in seen:raise SafetyError("Duplicate backup entry.")
        seen.add(rel)
        if j.get("mode")=="animations":
            if not rel.parts or rel.parts[0]!="bundles" or rel.suffix.lower()!=".bundle":raise SafetyError("Unsafe animation backup entry.")
        elif j.get("mode")=="quests":
            if rel.parts[:2]!=("db","CustomQuests") or rel.suffix.lower()!=".json":raise SafetyError("Unsafe quest backup entry.")
        elif j.get("mode")=="epic-server":
            if len(rel.parts)!=1 or rel.name.casefold()!="epicsaio.dll":raise SafetyError("Unsafe Epic server backup entry.")
        elif j.get("mode")=="epic-server-data":
            from quest_migration import epic_quest_path
            from magnifier_migrate import epic_asset_path
            if not (len(rel.parts)==1 and rel.name.casefold()=="epicsaio.dll" or epic_quest_path(rel) or epic_asset_path(rel)):
                raise SafetyError("Unsafe Epic server/data backup entry.")
        else:raise SafetyError("Unknown file backup mode.")
        target=checked_path(dest,rel);backup=checked_path(base,rel)
        if digest(backup)!=record["before"]:raise SafetyError(f"Original backup is damaged: {rel}")
        if digest(target)!=record["after"]:raise SafetyError(f"{rel} has changed since this repair. Restore a newer backup first.")
        entries.append((rel,target,backup,record))
    needed=sum(target.stat().st_size for _,target,_,_ in entries)
    if shutil.disk_usage(folder).free<needed+max((target.stat().st_size for _,target,_,_ in entries),default=0):
        raise SafetyError("Not enough disk space to preserve replaced files.")
    retained=folder/("replaced-"+stamp());retained.mkdir()
    for rel,target,_,record in entries:
        p=checked_path(retained,rel);p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,p)
        if digest(p)!=record["after"]:raise SafetyError("Could not verify current-file backup.")
    written=[]
    try:
        ensure_game_closed()
        for rel,target,backup,record in entries:
            if digest(target)!=record["after"]:raise SafetyError(f"{rel} changed during restore.")
            atomic_copy(backup,target);written.append((target,retained/rel))
            if digest(target)!=record["before"]:raise SafetyError(f"Restore verification failed: {rel}")
    except Exception:
        for target,replaced in reversed(written):
            atomic_copy(replaced,target)
        raise
    journal_update(folder,j,"restored",replaced=str(retained))
    log(f"Restored {len(entries)} original {j['mode']} files for {j['name']}. Replaced files retained.")
    return folder

def list_backups(installation):
    if not installation.backups.is_dir() or linked(installation.backups):
        return []
    out=[]
    for p in children(installation.backups):
        try:
            d=json.loads((p/"BACKUP.json").read_text(encoding="utf-8"))
            if d.get("mods")==str(installation.mods) and (d.get("state")=="installed" or
                ((p/"original").is_dir() and d.get("state") in ("preparing","backup_saved","recovery_needed"))):
                out.append((p,d))
        except (OSError,ValueError): pass
    return sorted(out,key=lambda x:x[1].get("created",""),reverse=True)

def restore_backup(installation, folder, log=print):
    ensure_game_closed()
    root=installation.backups
    folder=resolved(folder)
    if folder.parent!=root.resolve() or linked(folder) or linked(root):
        raise SafetyError("Choose an original backup from this installation.")
    j=json.loads((folder/"BACKUP.json").read_text(encoding="utf-8"))
    if j.get("mods")!=str(installation.mods) or j.get("state") not in ("installed","preparing","backup_saved","recovery_needed"):
        raise SafetyError("Backup is not available for restoration.")
    name=j["name"]
    if Path(name).name!=name or name in (".","..") or not name:
        raise SafetyError("Unsafe backup name.")
    dest=installation.mods/name
    if str(dest)!=j.get("destination") or resolved(dest)!=dest:
        raise SafetyError("Backup target mismatch.")
    if j.get("kind")=="file_repair":
        return undo_file_repair(installation,folder,j,log)
    original=folder/"original"
    if j["original_exists"] and (not original.is_dir() or linked(original)):
        raise SafetyError("Original backup folder is missing.")
    if dest.exists() and (not dest.is_dir() or linked(dest)):
        raise SafetyError("Installed folder is not a regular directory.")
    previous=folder/("replaced-"+stamp())
    # A rollback never deletes the replacement, even when it is a new mod.
    if dest.exists(): os.replace(dest,previous)
    try:
        if j["original_exists"]:
            os.replace(original,dest)
    except OSError:
        if previous.exists() and not dest.exists(): os.replace(previous,dest)
        raise
    journal_update(folder,j,"restored", replaced=str(previous) if previous.exists() else None)
    log(f"Restored {name}; replaced copy retained in {folder}")
    return folder
