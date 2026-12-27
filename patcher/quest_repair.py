"""Internal custom quest repair and backup helpers used by the unified launcher."""
from __future__ import annotations
import datetime
import json
import os
from pathlib import Path
import quest_migration as qm

VERSION="0.7.0"

def report_text(r):
    lines=[f"SPT 5.0 WTT QUEST REPAIR ({VERSION})",f"Mode: {r['mode']}",
           f"Mod folder: {r['input']}",f"Status: {r['status']}","",
           "Only custom quest JSON is examined. No weapon bundles, DLLs, TCF files, or save profiles are modified.",
           "Static JSON schema validation only; full game compatibility requires a server test.",""]
    for k,v in r["counts"].items():lines.append(f"{k}: {v}")
    if r.get("quest_backup"):lines.extend(["","Original JSON backup: "+r["quest_backup"],"To restore, stop the server and copy the backed-up db folder over the chosen mod folder, replacing its corresponding JSON files."])
    q=r.get("quest_migration",{})
    for f in q.get("files", []):
        for c in f["changes"]:
            lines.append(f"{f['path']} | {c['id']} | add: "+", ".join(c["added_fields"]))
    lines.extend("REVIEW "+e for e in q.get("errors",[]))
    lines.extend(r["global_notes"])
    return "\n".join(lines)+"\n"

def run_quest_only(mod,outparent,apply=False,log=print):
    root=Path(mod).resolve();outparent=Path(outparent).resolve()
    from epic_compat import is_epic
    if is_epic(root):raise ValueError("Epic's AIO quest schema has not been verified. Use its server compatibility profile.")
    if not root.is_dir():raise ValueError("Select the converted mod folder containing db / CustomQuests.")
    if outparent==root or root in outparent.parents or any(p.name.lower()=="mods" for p in [outparent,*outparent.parents]):
        raise ValueError("Choose an output/report folder outside the mod and live mods directory.")
    runfolder=outparent/(root.name+"-QUESTS-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    runfolder.mkdir(parents=True,exist_ok=False)
    backup=runfolder/"quest-backup"
    r={"version":VERSION,"input":str(root),"output":str(root) if apply else None,
       "mode":"QUEST REPAIR (IN PLACE; BACKUP)" if apply else "QUEST SCAN",
       "status":"INCOMPLETE","counts":{},"global_notes":[]}
    def save():
        qm.atomic_bytes(runfolder/"REPORT.json",json.dumps(r,indent=2,ensure_ascii=False).encode())
        qm.atomic_bytes(runfolder/"REPORT.txt",report_text(r).encode("utf-8"))
    try:
        log("Checking custom quest JSON only.")
        changes,info=qm.plan(root);r["quest_migration"]=info
        r["counts"]={key:info[key] for key in ("files_checked","quests_checked","files_to_change","quests_to_migrate","fields_to_add")}
        log(f"{info['quests_checked']} quests checked; {info['quests_to_migrate']} need migration; {info['fields_to_add']} missing fields.")
        if not info["found"]:raise ValueError("db / CustomQuests not found. Select the converted mod folder, not db or the SPT root.")
        if info["errors"]:raise ValueError("Quest JSON requires manual review. No files were written.")
        if apply and changes:
            r["quest_backup"]=str(backup);save()
            log("Saving original JSON to "+str(backup))
            qm.apply(root,changes,backup=backup)
            r["counts"]["files_changed"]=len(changes)
            r["status"]="COMPLETED — QUEST JSON MIGRATED; TEST SERVER"
        elif apply:
            r["counts"]["files_changed"]=0;r["status"]="COMPLETED — NO QUEST CHANGES NEEDED"
        else:r["status"]="COMPLETED — QUEST SCAN ONLY"
    except Exception as ex:
        r["status"]="FAILED — REVIEW BEFORE STARTING SERVER";r["global_notes"].append("ERROR "+str(ex));log("ERROR "+str(ex))
    finally:save()
    log(r["status"]);log("Report: "+str(runfolder/"REPORT.txt"))
    return r,runfolder
