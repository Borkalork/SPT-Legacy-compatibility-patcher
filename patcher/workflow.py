"""User-facing batch operations over the existing V4 validated repair engine."""
from __future__ import annotations
from dataclasses import dataclass, replace
from pathlib import Path
import json
import re
import shutil
from installer import (Installation, SafetyError, tree_snapshot, require_outside,
                       write_plan, stamp, write_json, ensure_game_closed, eligible, register_file_backup, installed_inventory, deploy, quest_only_candidate)

@dataclass
class Options:
    shader: bool = True
    audio: bool = True
    animation: bool = True
    local_identity: bool = True
    animation_filter: str = ""
    legacy_root: str | None = None
    install_review: bool = True
    server_path: str | None = None

def validate_setup(installation, mode, options):
    if not installation.mods.is_dir():
        raise SafetyError("Select your SPT installation folder first.")
    if mode in ("full", "server") and (not installation.commonlib or not installation.commonlib.is_file()):
        raise SafetyError("CommonLib server DLL was not found. Use Advanced settings to select WTT-ServerCommonLib.dll.")
    if mode == "animations" or mode == "full" and (options.shader or options.animation):
        if not installation.shaders or not installation.shaders.is_file():
            raise SafetyError("SPT game shaders were not found. Select the game folder or use Advanced settings.")
        from binary import Bundle
        try:
            engine = Bundle(installation.shaders.read_bytes()).revision
            if not engine.startswith("6000."): raise ValueError(f"Unity {engine}, expected Unity 6")
        except Exception as e:
            raise SafetyError(f"The selected shaders file isn't a supported Unity 6 game bundle: {e}") from e
    if mode in ("full", "server"):
        from managed import discover_targets
        if "WTT-ServerCommonLib" not in discover_targets([installation.commonlib]):
            raise SafetyError("CommonLib must be the verified 4.0.x server assembly, not its client plugin or an older version.")

def progress_summary(r):
    c=r.get("counts",{})
    if "duplicate_ids" in c:return f"{c.get('unique_ids',0):,} item IDs checked • {c['duplicate_ids']:,} duplicate IDs • {c.get('unrecognized_files',0):,} unrecognized files • {c.get('conflicting_bundle_keys',0):,} conflicting bundle keys"
    parts=[]
    for key,label in (("shader_refs","shader references"),("optic_shader_schema_repairs","optic schema shader references"),("effect_refs","effect references"),("optic_repairs","optic script repairs"),("audio_clips","sound clips converted"),("audio_preserved","previously converted audio clips preserved"),("animation_remaps","animation references"),("ads_controllers","ADS controllers restored"),("ads_templates","ADS templates"),("item_categories","weapon categories"),("item_categories_unresolved","unresolved weapon categories"),
                      ("remapped","animation references"),("animation_normalized","rotations"),("normalized","rotations"),
                      ("quest_fields_to_add","quest fields"),("fields_to_add","quest fields"),("dlls_changed","server DLLs"),
                      ("duplicate_ids","duplicate IDs"),("animation_unresolved","unresolved animation references"),("unresolved","unresolved animation references"),
                      ("icons_checked","icon cameras checked"),("icon_repairs","preview repairs"),("material_guard_rejections","bundles kept original by integrity guard"),("texture_refs_checked","texture references checked"),("texture_dependencies_added","missing texture dependencies restored"),("review_entries","bundles with review flags"),("cache_hits","cached bundles")):
        if c.get(key):
            singular={"audio_clips":"sound clip converted","audio_preserved":"previously converted audio clip preserved","review_entries":"bundle with review flags","icons_checked":"icon camera checked","texture_refs_checked":"texture reference checked","texture_dependencies_added":"missing texture dependency restored","material_guard_rejections":"bundle kept original by integrity guard"}
            parts.append(f"{c[key]:,} {label if c[key]!=1 else singular.get(key,label.removesuffix('s'))}")
    if c.get("review_entries") and any(k in c for k in ("review_blocked_bundles","review_preserved_icon_bundles","review_other_bundles")):
        parts.append(f"review breakdown: {c.get('review_blocked_bundles',0)} integrity-blocked, {c.get('review_preserved_icon_bundles',0)} icon-view-only, {c.get('review_other_bundles',0)} other")
    return " • ".join(parts) if parts else "No supported changes reported"

def run_batch(installation, sources, out, mode, apply, options, emit, stop=None, *, auto_install=False, skipped=()):
    import patcher
    from fast_pipeline import BatchResources
    shared=BatchResources()
    from animation_tools import run_animations
    from quest_repair import run_quest_only
    from conflicts import run_conflicts
    from epic_compat import is_epic, run as run_epic, install_staged
    sources=[Path(p).resolve() for p in sources]
    if mode!="conflicts" and not sources and not skipped: raise SafetyError("No supported mod folders found.")
    out=require_outside(out,installation,sources)
    out.mkdir(parents=True,exist_ok=True)
    validate_setup(installation,"server" if mode=="full" and sources and all(is_epic(p) for p in sources) else mode,options)
    if apply: ensure_game_closed()
    batch=out/("BATCH-"+stamp());batch.mkdir()
    results=[]
    def log(s):emit("log",str(s))
    def record(row):
        results.append(row)
        write_json(batch/"SUMMARY.json",results)
        lines=["SPT 5.0 WTT Patcher V44 BETA 2 — batch summary",
               "Static validation only. Review flags are not confirmed in-game defects. Test in game.",""]
        for x in results: lines.extend([f'{x["name"]}: {x["status"]}',x["summary"],x.get("report") or "",("Backup: "+x["backup"]) if x.get("backup") else "", ""])
        (batch/"SUMMARY.txt").write_text("\n".join(lines),encoding="utf-8")
        emit("result",row)
    # Report actual server assembly discovery before starting any per-mod edits.
    # Preflight is diagnostic-only; existing DLL/API guards still decide which mods are safe.
    if mode in ("full","server"):
        from managed import TARGETS, target_version
        from server_bundle import candidate_paths
        emit("phase",(0,1,"Locating actual SPT 5.0 server assemblies"))
        notes=[]
        def note(message):
            notes.append(str(message));log(message)
        targets={}
        try:
            hint=next((p for p in sources if eligible(p)),installation.mods)
            paths=[installation.commonlib] if installation.commonlib else []
            paths.extend(candidate_paths(hint,installation.shaders,installation.commonlib,options.server_path or installation.runtime,TARGETS,log=note))
            targets,details=shared.server(paths,log)
            for message in details:note(message)
        except Exception as e:note("REVIEW server discovery: "+str(e))
        missing=sorted(set(TARGETS)-set(targets))
        identities=[n+" "+ ".".join(map(str,target_version(n,targets))) for n in sorted(targets)]
        release= ".".join(map(str,target_version("SPTarkov.Server.Core",targets)[:3])) if "SPTarkov.Server.Core" in targets else None
        note("Verified assembly identities: "+(", ".join(identities) or "none"))
        if release:note("Detected installed SPT release: "+release)
        if missing:note("Unverified assembly identities: "+", ".join(missing))
        if missing:note("If server assemblies are not located, select SPT.Server.lnk or its actual EXE/DLL/folder in Advanced settings. Unverified server DLL changes remain blocked.")
        diagnostic=batch/"SERVER-DEPENDENCIES.txt"
        diagnostic.write_text("\n".join(notes)+"\n",encoding="utf-8")
        record(dict(name="SPT server assembly discovery",status="REVIEW — SERVER ASSEMBLIES MISSING" if missing else "VERIFIED — SERVER ASSEMBLIES FOUND",summary=("SPT "+release+" • " if release else "")+"Verified "+str(len(targets))+"/"+str(len(TARGETS))+" target assemblies"+("; missing "+", ".join(missing) if missing else ""),report=str(diagnostic),plan=None,counts={"verified_server_assemblies":len(targets)}))
    # Automatic duplicate-check: only what the scanner can recognize.
    if mode in ("full","conflicts"):
        try:
            emit("phase",(0,1,"Checking installed mods for duplicate item IDs"))
            cr,cf=run_conflicts(installation.mods,batch,log=log)
            record(dict(name="Installed mod conflicts",status=cr["status"],summary=progress_summary(cr),report=str(cf/"REPORT.txt"),plan=None,counts=cr.get("counts",{})))
        except Exception as e:
            record(dict(name="Installed mod conflicts",status="REVIEW — SCAN FAILED",summary=str(e),report=None,plan=None))
        if mode=="conflicts":return results,batch
    for p, reason in skipped:
        record(dict(name=p.name, status="SKIPPED", summary=reason, report=None, plan=None))
    n=len(sources)
    for i,source in enumerate(sources):
        if stop and stop.is_set():
            log("Stopped between mods. Completed results were kept.")
            for remaining in sources[i:]:
                record(dict(name=remaining.name,status="SKIPPED — STOPPED",summary="Batch stopped before processing this mod",report=None,plan=None))
            break
        job_mode="quests" if mode=="full" and source.parent==installation.mods and quest_only_candidate(source) else mode
        emit("phase",(i,n,f"{source.name}: checking source"))
        def progress(done,total,detail):
            emit("phase",(i+(0.9 if auto_install else 1.0)*(done/max(total,1)),n,f"{source.name} — {detail}"))
        def modlog(s):
            log(s)
            if job_mode=="animations":
                m=re.match(r"^\[(\d+)/(\d+)\] (.*)",str(s))
                if m: progress(int(m[1]),int(m[2]),m[3])
        try:
            if apply: ensure_game_closed()
            plan=None
            if is_epic(source) and job_mode in ("full","server"):
                r,folder=run_epic(source,installation.shaders,installation.commonlib,batch,
                    apply=apply,serverdir=options.server_path or installation.runtime,log=modlog,optics=job_mode=="full" and options.shader)
                status=r["status"];backup=None
                if apply and r.get("file_repairs") and status.startswith("COMPLETED"):
                    if auto_install and options.install_review and source.parent==installation.mods:
                        try:
                            install_staged(source,folder,r)
                            status="INSTALLED — EPIC FILES; REVIEW REQUIRED"
                            # Only index a successful write. The original is independently
                            # backed up and verified before the DLL replacement.
                            try:backup=register_file_backup(installation,source,folder,r,"epic-server-data")
                            except Exception as e:log("Restore registration failed; original files retained in "+str(folder/"server-backup")+": "+str(e))
                            if not backup:backup=folder/"server-backup"
                        except Exception as e:
                            status="INSTALL ERROR — CHECK BACKUP"
                            log(str(e))
                    else:
                        status="READY — EPIC FILES; REVIEW REQUIRED"
                summary=progress_summary(r)+(" • Server, recognized quests and content-detected optic layouts; unrelated assets and original client plugin unchanged." if job_mode=="full" and options.shader else " • Server code and recognized quest schema only.")
                if status.startswith("FAILED"):summary+=" "+"; ".join(n for n in r["global_notes"] if n.startswith("ERROR"))
                record(dict(name=source.name,status=status,summary=summary,report=str(folder/"REPORT.txt"),plan=None,
                            counts=r["counts"],repair_status=r["status"],backup=str(backup) if backup else None))
                emit("phase",(i+1,n,f"{source.name}: finished"))
                continue
            if job_mode=="quests":
                # No need to copy multi-GB asset packs just to migrate a few JSON files.
                if not (source/"db"/"CustomQuests").is_dir():
                    record(dict(name=source.name,status="SKIPPED — NO CUSTOM QUESTS",summary="No supported db/CustomQuests folder",report=None,plan=None))
                    continue
                r,folder=run_quest_only(source,batch,apply=apply,log=modlog)
            elif job_mode=="animations":
                r,folder=run_animations(source,installation.shaders,batch,apply=apply,
                                        filter_text=options.animation_filter,legacy_root=options.legacy_root,log=modlog)
            else:
                if not eligible(source):raise SafetyError("Mod does not have a supported manifest and server DLL.")
                if job_mode=="server" and apply: raise SafetyError("Server check is read-only.")
                if apply and source.parent != installation.mods and (installation.mods/source.name).exists():
                    raise SafetyError("A same-name mod is already installed. Select that installed mod instead.")
                before=tree_snapshot(source) if apply else None
                r,folder=patcher.run(source,installation.shaders,installation.commonlib,batch,
                        apply=apply,local_identity=options.local_identity,do_shader=options.shader,
                        do_audio=options.audio,do_animation=options.animation,serverdir=installation.runtime,
                        legacy_root=options.legacy_root,only=set() if job_mode=="server" else None,log=modlog,progress=progress,
                        resources_cache=shared,cache_dir=out/"V30-SCAN-CACHE",force_copy=source.parent!=installation.mods,server_path=options.server_path,installed_mods_dir=installation.mods)
                if apply and r["status"].startswith("COMPLETED"):
                    # Avoid reinstalling an unchanged live mod. Only discard a fresh, identical working copy.
                    c=r["counts"]
                    if source.parent==installation.mods and not any(c.get(k,0) for k in ("changed_bundles","dlls_changed","quest_files_changed","ads_template_files_changed","item_category_files_changed","manifest_changed")):
                        log("No repairable changes were found; install not needed.")
                        prepared=folder/source.name
                        if prepared.is_dir() and not prepared.is_symlink() and tree_snapshot(prepared)==before and tree_snapshot(source)==before:
                            shutil.rmtree(prepared)
                            log("Discarded identical temporary working copy; original remains installed.")
                    else:
                        plan=write_plan(folder,installation,source,before,r,folder/source.name)
            backup=None
            if apply and job_mode in ("quests","animations") and r["status"].startswith("COMPLETED"):
                try:backup=register_file_backup(installation,source,folder,r,job_mode)
                except Exception as ex:log("Original file backups preserved in report directory; undo registration failed: "+str(ex))
            status=r["status"]
            summary=progress_summary(r)
            if apply and job_mode=="full" and status.startswith("COMPLETED"):
                if plan and auto_install:
                    if "REVIEW" in status and not options.install_review:
                        status="READY — REVIEW REQUIRED"
                    else:
                        emit("phase",(i+0.95,n,f"{source.name}: installing and saving original"))
                        try:
                            backup=deploy(plan,installation,log)
                            plan=None
                            status="INSTALLED — REVIEW REQUIRED" if "REVIEW" in status else "INSTALLED — STATIC CHECKS PASSED"
                        except Exception as e:
                            log(f"Install error for {source.name}: {e}")
                            status="INSTALL ERROR — CHECK BACKUP"
                            summary+=" • "+str(e)
                elif not plan:
                    status="UNCHANGED — REVIEW REQUIRED" if "REVIEW" in status else "UNCHANGED"
            if mode=="full" and job_mode=="quests" and status.startswith("COMPLETED"):
                if apply:
                    status="INSTALLED — QUESTS ONLY; REVIEW REQUIRED" if r["counts"].get("files_changed") else "UNCHANGED — QUESTS ONLY; REVIEW REQUIRED"
                else:status="COMPLETED — QUESTS ONLY; REVIEW REQUIRED"
                summary+=" • Only quest JSON validated; other mod compatibility not established"
            if status.startswith("FAILED"):
                summary += " • " + "; ".join(n for n in r.get("global_notes",[]) if n.startswith("ERROR"))
            record(dict(name=source.name,status=status,summary=summary,
                        report=str(folder/"REPORT.txt"),plan=str(plan) if plan else None,counts=r.get("counts",{}),
                        repair_status=r["status"],
                        backup=str(backup or folder) if apply and job_mode in ("quests","animations") else str(backup) if backup else None))
        except Exception as e:
            log(f"{source.name}: {e}")
            record(dict(name=source.name,status="FAILED — NOT INSTALLED",summary=str(e),report=None,plan=None))
        emit("phase",(i+1,n,f"{source.name}: finished"))
    if mode=="full" and not (stop and stop.is_set()):
        # Actual item icon hashing and renderer geometry are separate from the
        # backend PNG download store. Never rotate random sptappdata images.
        try:
            from runtime_preview import run as runtime_preview
            emit("phase",(1,1,"Installing the client-side material, preview and ADS compatibility plugin"))
            row=runtime_preview(installation,batch,results,apply,log)
            record({"name":"Runtime shader / trader / inventory / gunsmith previews + ADS","plan":None,"report":None,**row})
        except Exception as e:
            record(dict(name="Runtime shader / trader / inventory / gunsmith previews + ADS",status="REVIEW — CLIENT PREVIEW INSTALLATION INCOMPLETE",summary=str(e),report=None,plan=None))
    if mode=="full":
        # Development catalog is diagnostic only; it never changes repair eligibility.
        try:
            from compatibility_catalog import audit, render
            coverage=audit(results)
            report=batch/"V44-CATALOG-COVERAGE.txt"
            report.write_text(render(results),encoding="utf-8")
            matched=sum(bool(row["batch_rows"]) for row in coverage)
            record(dict(name="V44 development catalog coverage",status="REVIEW — CANDIDATE IDENTITIES ONLY",
                        summary=f"{matched}/9 catalog entries reported by folder alias; exact versions and in-game compatibility unverified.",
                        report=str(report),plan=None))
        except Exception as e:
            log("REVIEW catalog diagnostic unavailable: "+str(e))
    return results,batch


def run_all(installation, out, apply, options, emit, stop=None, *, external=()):
    """One-click full repair: inventory fresh at execution, then repair and deploy serially."""
    supported, skipped=installed_inventory(installation)
    sources=[p for p,_ in supported]
    names={p.name.casefold() for p in sources}
    # Explicitly added external sources can participate, but never replace a same-name mod.
    for p in external:
        p=Path(p).resolve()
        if p.parent==installation.mods:
            continue
        if p.name.casefold() in names or (installation.mods/p.name).exists():
            skipped.append((p, "External folder has a same-name installed mod; installed folder takes priority"))
        elif not eligible(p) or "commonlib" in p.name.casefold():
            skipped.append((p, "Unsupported external source"))
        else:
            sources.append(p); names.add(p.name.casefold())
    emit("log",f"Automatic inventory: {len(sources)} supported mod(s), {len(skipped)} skipped folder(s).")
    # All asset stages are mandatory in automatic mode; advanced targeted mode is separate.
    options=replace(options,shader=True,audio=True,animation=True,animation_filter="")
    return run_batch(installation,sources,out,"full",apply,options,emit,stop,
                     auto_install=apply,skipped=skipped)
