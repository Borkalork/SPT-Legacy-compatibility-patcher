"""Conservative SPT 5.0 migration for WTT custom EFT quest definitions.

Only the six missing fields verified in the supplied SPT 5.0 reference
are added. Existing values, objectives, rewards, IDs and localization are
not modified. No vanilla quest data or third-party mod assets are bundled.
"""
from __future__ import annotations
import copy
import hashlib
import json
import os
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

DEFAULTS = {
    "status": 0,
    "progressSource": "eft",
    "rankingModes": [],
    "gameModes": [],
    "arenaLocations": [],
    "acceptanceAndFinishingSource": "eft",
}
# Verified in all 866 quests in the user's SPT 5.0 reference.
# These are localization keys, not invented quest text.
LOCALIZED_FIELDS = ("failMessageText", "note", "declinePlayerMessage", "changeQuestMessageText")
SKIP_DIRS = {"locales", "locale", "questassort", "images"}
SKIP_FILES = {"questsidedata.json", "questside.json"}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")

def load_json(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)

def json_bytes(document, original):
    # Preserve BOM convention and CRLF convention. Formatting may change.
    text = json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if b"\r\n" in original:
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8-sig" if original.startswith(b"\xef\xbb\xbf") else "utf-8")

def quest_like(q):
    return isinstance(q, dict) and isinstance(q.get("_id"), str) and bool(q["_id"]) and isinstance(q.get("traderId"), str) and isinstance(q.get("conditions"), dict) and isinstance(q.get("rewards"), dict)

def entries(document):
    """Recognize single quests, arrays or ID-keyed dictionaries, never deep-edit arbitrary JSON."""
    if quest_like(document):
        return [document]
    if isinstance(document, list):
        if all(quest_like(q) for q in document):
            return document
    elif isinstance(document, dict):
        if all(quest_like(q) and key == q["_id"] for key,q in document.items()):
            return list(document.values())
    raise ValueError("unrecognized quest JSON layout (expected quest, quest array, or ID-keyed quest map)")

def migration(document, *, localized_required=False):
    """Return the migrated document and per-quest added fields. Fail closed on ambiguity."""
    target = copy.deepcopy(document)
    original_entries = entries(document)
    target_entries = entries(target)
    changes = []
    seen = set()
    for original, q in zip(original_entries, target_entries):
        qid = q["_id"]
        if qid in seen:
            raise ValueError(f"duplicate quest ID {qid}")
        seen.add(qid)
        defaults = dict(DEFAULTS)
        if localized_required:
            defaults.update({field: qid + " " + field for field in LOCALIZED_FIELDS})
        absent = [key for key in defaults if key not in q]
        # Validate the known schema without overriding existing values.
        for key, default in defaults.items():
            if key in q and type(q[key]) is not type(default):
                raise ValueError(f"{qid}: {key} has unexpected type {type(q[key]).__name__}")
        if not absent:
            continue
        # Do not assume Arena or mixed-platform quests use standard EFT defaults.
        if q.get("progressSource", "eft") != "eft" or q.get("acceptanceAndFinishingSource", "eft") != "eft" or any(q.get(k, []) for k in ("rankingModes", "gameModes", "arenaLocations")):
            raise ValueError(f"{qid}: nonstandard/Arena quest missing fields; manual review required")
        for key in absent:
            q[key] = copy.deepcopy(defaults[key])
        changes.append({"id": qid, "added_fields": absent})
        assert {k:v for k,v in q.items() if k not in absent} == original
    return target, changes

@dataclass
class Change:
    relative: Path
    before: bytes
    after: bytes
    quests: list[dict]

def linked(p):
    return p.is_symlink() or getattr(p, "is_junction", lambda: False)()

def checked_path(root, relative):
    """Ensure no symlinks/junctions are used to leave the chosen mod/backup directory."""
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("unsafe relative path")
    p = root
    for part in relative.parts:
        p = p / part
        if linked(p):
            raise ValueError("symlink/junction not supported: " + str(p))
    p.resolve().relative_to(root.resolve())
    return p

def epic_quest_path(relative):
    # Epic loads db/CustomQuests/<trader>/Quests/*.json. Only this
    # definition layout is eligible; don't rewrite locales or assort data.
    rel = Path(relative)
    parts = tuple(p.casefold() for p in rel.parts)
    return (not rel.is_absolute() and ".." not in rel.parts and
            parts[:2] == ("db", "customquests") and "quests" in parts[2:-1]
            and rel.suffix.lower() == ".json"
            and not any(p in SKIP_DIRS for p in parts[2:-1])
            and rel.name.casefold() not in SKIP_FILES)

def plan(root, *, localized_required=False, quest_dirs_only=False):
    """Read all relevant source JSONs; return plan and report-safe details."""
    root = Path(root).resolve()
    base = checked_path(root, Path("db") / "CustomQuests")
    info = {"found": base.is_dir(), "files_checked": 0, "quests_checked": 0,
            "files_to_change": 0,"quests_to_migrate": 0,"fields_to_add": 0,
            "files": [], "errors": []}
    changes = []
    if not base.is_dir():
        return changes, info
    # Walk only CustomQuests. Skip locales, assort data and images entirely.
    for folder, dirs, files in os.walk(base, followlinks=False):
        parent = Path(folder)
        for d in dirs[:]:
            if d.casefold() in SKIP_DIRS:
                dirs.remove(d)
            elif linked(parent / d):
                info["errors"].append("Linked quest folder not supported: "+str((parent/d).relative_to(root)))
                dirs.remove(d)
        for file in sorted(files):
            if not file.lower().endswith(".json") or file.casefold() in SKIP_FILES:
                continue
            rel = (parent/file).relative_to(root)
            if quest_dirs_only and not epic_quest_path(rel):
                continue
            try:
                path = checked_path(root, rel)
                if not path.is_file() or path.stat().st_size > 64*1024*1024:
                    raise ValueError("not a regular quest JSON file or too large")
                before = path.read_bytes()
                document = load_json(before)
                qs = entries(document)
                info["files_checked"] += 1
                info["quests_checked"] += len(qs)
                target, migrated = migration(document, localized_required=localized_required)
                if migrated:
                    after = json_bytes(target, before)
                    assert load_json(after) == target
                    repeated, again = migration(load_json(after), localized_required=localized_required)
                    assert not again and repeated == target
                    changes.append(Change(rel,before,after,migrated))
                info["files"].append({"path":rel.as_posix(),"quests":len(qs),"changes":migrated,
                                      "original_sha256":digest(before),
                                      "patched_sha256":digest(after) if migrated else digest(before)})
            except Exception as exc:
                info["errors"].append(f"{rel.as_posix()}: {exc}")
    info["files_to_change"] = len(changes)
    info["quests_to_migrate"] = sum(len(c.quests) for c in changes)
    info["fields_to_add"] = sum(len(q["added_fields"]) for c in changes for q in c.quests)
    if not info["files_checked"] and not info["errors"]:
        info["errors"].append("CustomQuests exists but no supported quest JSON was found")
    return changes,info

def atomic_bytes(path,data):
    fd,temp = tempfile.mkstemp(prefix=".wtt-quest-",suffix=".tmp",dir=path.parent)
    temp=Path(temp)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        if path.exists():
            shutil.copymode(path,temp)
        os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()

def apply(root, changes, backup=None):
    """Write only planned files, with verified original-byte backups before in-place edits.

    A full patched-copy run may omit backup because its source stays untouched.
    An in-place quest-only run must provide a new backup folder outside the mod.
    """
    root=Path(root).resolve()
    if not changes:return
    for c in changes:
        path=checked_path(root,c.relative)
        if path.read_bytes()!=c.before:
            raise ValueError(f"{c.relative}: changed since scan; no quest files written")
    if backup is not None:
        backup=Path(backup).resolve()
        if backup==root or root in backup.parents:
            raise ValueError("backup must be outside the selected mod")
        backup.mkdir(parents=True,exist_ok=False)
        for c in changes:
            dest=checked_path(backup,c.relative)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:f.write(c.before)
            if dest.read_bytes()!=c.before:
                raise IOError("backup verification failed: "+str(dest))
    written=[]
    try:
        for c in changes:
            path=checked_path(root,c.relative)
            if path.read_bytes()!=c.before:
                raise ValueError(f"{c.relative}: changed during repair")
            atomic_bytes(path,c.after)
            written.append(c)
            if path.read_bytes()!=c.after:
                raise IOError("write verification failed: "+str(path))
    except Exception as error:
        rollback_failed=[]
        for c in reversed(written):
            try:
                path=checked_path(root,c.relative)
                if path.read_bytes()!=c.after:
                    raise IOError("file was changed after repair")
                atomic_bytes(path,c.before)
                if path.read_bytes()!=c.before:raise IOError("rollback verification failed")
            except Exception as exc:rollback_failed.append(f"{c.relative}: {exc}")
        if rollback_failed:
            raise RuntimeError(f"{error}; rollback incomplete; restore backups: {'; '.join(rollback_failed)}") from error
        raise RuntimeError(f"{error}; any completed writes were rolled back") from error
