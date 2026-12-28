"""Build and install the independent preview and ADS client plugin on the local SPT machine."""
from __future__ import annotations
import json,os,re,shutil,subprocess,hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from installer import ensure_game_closed,linked,stamp,write_json

ID=re.compile(r"^[0-9a-f]{24}$",re.I)
PLUGIN="SPT-WTT-PreviewCompat"
DLL="SPT.WTT.PreviewCompat.dll"
REQUIRED=("BepInEx.Core.dll","BepInEx.Unity.IL2CPP.dll","0Harmony.dll","Il2CppInterop.Runtime.dll","Il2Cppmscorlib.dll","UnityEngine.CoreModule.dll","Assembly-CSharp.dll")
OPTIONAL=("BepInEx.Unity.Common.dll","Il2CppInterop.Common.dll","UnityEngine.dll","UnityEngine.AnimationModule.dll","UnityEngine.PhysicsModule.dll","UnityEngine.IMGUIModule.dll","UnityEngine.UI.dll","Il2CppSystem.dll","Il2CppSystem.Core.dll","Comfort.dll","Diz.Resources.dll","BitPacking.dll")

def normal_key(s):return s.replace("\\","/").lstrip("/").casefold()
def definitions(d):
    if isinstance(d,list):
        for v in d:yield from definitions(v)
    elif isinstance(d,dict):
        if isinstance(d.get("overrideProperties"),dict) or isinstance(d.get("_props"),dict):
            for k in ("_id","id","itemId","newItemId","tpl"):
                i=d.get(k)
                if isinstance(i,str) and ID.fullmatch(i):
                    yield i.casefold(),d;break
        for k,v in d.items():
            if ID.fullmatch(k) and isinstance(v,dict):yield k.casefold(),v
            elif k in ("items","Items","CustomItems","customItems","data") and isinstance(v,(list,dict)):
                yield from definitions(v)
def prefab(d):
    props=d.get("overrideProperties",d.get("_props",{}))
    if not isinstance(props,dict):return None
    p=props.get("Prefab")
    if isinstance(p,dict) and isinstance(p.get("path"),str):return normal_key(p["path"])
    return None

def gather(mods,rows):
    """Only installed/unchanged mods with exact inspected legacy prefab pairs."""
    model_map={};ambiguous=set();hands_conflicts=set();ids=set();details=[]
    for row in rows:
        if not row.get("status","").startswith(("INSTALLED","UNCHANGED","COMPLETED")) or not row.get("report"):continue
        mod=Path(mods)/row["name"];path=Path(row["report"]).with_name("REPORT.json")
        if not mod.is_dir() or not path.is_file():continue
        try:r=json.loads(path.read_text(encoding="utf-8"))
        except Exception:continue
        keys={}
        for entry in r.get("bundles",[]):
            if entry.get("status","").startswith("skipped"):continue
            targets=entry.get("preview_targets") or []
            if not targets:continue
            key=normal_key(entry["key"]);keys[key]=[]
            for target in targets:
                outer,inner=target.get("container"),target.get("model")
                if not all(isinstance(x,str) and x and len(x)<=200 and not any(c in x for c in "\r\n\t") for x in (outer,inner)):continue
                pair=(outer.casefold(),inner.casefold());axis=target.get("axis");up=target.get("up")
                if pair in model_map:
                    old=model_map[pair]
                    if old.get("legacy_hands_controller")!=target.get("legacy_hands_controller"):hands_conflicts.add(pair)
                    old["duplicate_full_model_name"]=bool(old.get("duplicate_full_model_name") or target.get("duplicate_full_model_name"))
                    # Retain the known pair when offline frames conflict: the live
                    # rig-marker path can still resolve it without guessing a stored axis.
                    old_simple=old.get("simple_model");new_simple=target.get("simple_model")
                    if old_simple!=new_simple:old["simple_model"]=None
                    for field,value in (("axis",axis),("up",up)):
                        if old.get(field) and value and sum(x*y for x,y in zip(old[field],value))<.97:
                            ambiguous.add(pair)
                        elif old.get(field) is None and value is not None:old[field]=value
                else:model_map[pair]={"container":outer,"model":inner,"axis":axis,"up":up,"frame_evidence":target.get("frame_evidence"),"simple_model":target.get("simple_model"),"legacy_hands_controller":target.get("legacy_hands_controller"),"duplicate_full_model_name":bool(target.get("duplicate_full_model_name"))}
                keys[key].append(pair)
        found=set();item_models={}
        for rel in ("db/CustomItems","content/items"):
            d=mod/rel
            if not d.is_dir() or linked(d):continue
            for f in d.rglob("*.json"):
                if linked(f) or f.stat().st_size>20*1024*1024 or not f.resolve().is_relative_to(mod.resolve()):continue
                try:
                    for i,v in definitions(json.loads(f.read_text(encoding="utf-8-sig"))):
                        k=prefab(v)
                        if k and k in keys and keys[k]:
                            found.add(i)
                            if len(set(keys[k]))==1:
                                item_models[i]=model_map[keys[k][0]]["model"]
                except (OSError,ValueError,TypeError):continue
        ids.update(found);details.append({"mod":mod.name,"bundle_keys":len(keys),"item_ids":len(found),"item_models":item_models})
    models=[]
    for k,v in sorted(model_map.items()):
        if k in hands_conflicts:v["legacy_hands_controller"]=None
        if k in ambiguous:v.update(axis=None,up=None,frame_evidence="conflicting stored frames; live marker resolution")
        models.append(v)
    return models,sorted(ids),details

def tsv(models,ids,details=()):
    mapping={};conflicts=set()
    for row in details:
        for i,name in row.get("item_models",{}).items():
            if i in mapping and mapping[i]!=name:conflicts.add(i)
            mapping[i]=name
    lines=["I\t"+i+("\t"+mapping[i] if i in mapping and i not in conflicts else "") for i in sorted(ids)]
    for m in models:
        a=m["axis"];u=m.get("up")
        def fields(v):return [format(float(x),".9g") for x in v] if v else ["","",""]
        lines.append("\t".join(["M",m["container"],m["model"],*fields(a),*fields(u)]))
        if m.get("duplicate_full_model_name"):
            lines.append("\t".join(["D",m["container"],m["model"]]))
        simple=m.get("simple_model")
        if isinstance(simple,str) and 0<len(simple)<=200 and not any(c in simple for c in "\r\n\t"):
            lines.append("\t".join(["S",m["container"],m["model"],simple]))
        h=m.get("legacy_hands_controller")
        if isinstance(h,str) and h and len(h)<=200 and not any(c in h for c in "\r\n\t"):
            lines.append("\t".join(["H",m["container"],m["model"],h]))
    return "\n".join(lines)+"\n"

def locate_client(installation):
    # The exact root containing the game interop. Never search unrelated disks.
    roots=[installation.root,installation.runtime,installation.root/"SPT_Game",installation.root/"Game",installation.root/"Client",installation.root/"EFT",installation.root/"Escape from Tarkov"]
    if installation.shaders:roots.insert(0,installation.shaders.parents[3])
    for root in roots:
        b=Path(root)/"BepInEx"
        if not linked(b) and (b/"interop/Assembly-CSharp.dll").is_file():return b
    return None

def references(b):
    refs={}
    for n in (*REQUIRED,*OPTIONAL):
        for d in ("core","interop","unity-libs"):
            p=b/d/n
            if p.is_file() and not linked(p):
                refs[n]=p;break
    return refs

def dotnet10():
    exe=shutil.which("dotnet")
    if not exe and os.name=="nt":
        p=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"dotnet/dotnet.exe"
        if p.is_file():exe=str(p)
    if not exe:return None,None
    try:
        result=subprocess.run([exe,"--list-sdks"],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0) if os.name=="nt" else 0)
        versions=re.findall(r"^(10\.\d+\.\d+)\s+\[",result.stdout,re.M)
        if versions:return exe,max(versions,key=lambda x:tuple(map(int,x.split("."))))
    except (OSError,subprocess.SubprocessError):pass
    return None,None

def project(path,refs):
    root=ET.Element("Project",Sdk="Microsoft.NET.Sdk")
    g=ET.SubElement(root,"PropertyGroup")
    for k,v in {"TargetFramework":"net10.0","AssemblyName":"SPT.WTT.PreviewCompat","OutputType":"Library","ImplicitUsings":"disable",
                "Nullable":"disable","LangVersion":"latest","EnableDefaultCompileItems":"true","GenerateAssemblyInfo":"true","RestoreIgnoreFailedSources":"true","NuGetAudit":"false"}.items():ET.SubElement(g,k).text=v
    item=ET.SubElement(root,"ItemGroup")
    for name,p in sorted(refs.items()):
        r=ET.SubElement(item,"Reference",Include=Path(name).stem)
        ET.SubElement(r,"HintPath").text=str(p.resolve());ET.SubElement(r,"Private").text="false"
    ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)

def collect_material_records(rows,mods=None,shaderfile=None,log=lambda _:None,diagnostics=None):
    from material_evidence import merge,scan_installed_mod
    records=[]
    for row in rows:
        if not row.get("status","").startswith(("INSTALLED","UNCHANGED","COMPLETED")) or not row.get("report"):continue
        try:
            r=json.loads(Path(row["report"]).with_name("REPORT.json").read_text(encoding="utf-8"))
            if r.get("compatibility_profile")=="epics-aio" and mods is not None:
                extra,notes=scan_installed_mod(Path(mods)/row["name"],shaderfile,log)
                records.extend(extra)
                if diagnostics is not None:diagnostics.extend(notes)
            records.extend(e.get("material_evidence",[]) for e in r.get("bundles",[]) if not e.get("status","").startswith("skipped"))
        except (OSError,ValueError,TypeError):continue
    return merge(records)

def run(installation,batch,rows,apply,log):
    models,ids,details=gather(installation.mods,rows)
    from material_targets import gather as gather_materials, lines as material_lines
    mat_names,mat_ids,mat_keys,mat_details=gather_materials(installation.mods,rows,models)
    mat_ids=sorted(set(mat_ids)|set(ids))
    from stock_preview_frame import catalog as stock_preview_catalog
    from animation_tools import game_root
    stock_frame,diagnostics=stock_preview_catalog(game_root(installation.shaders) if installation.shaders else None)
    for message in diagnostics:log(message)
    material_records=collect_material_records(rows,installation.mods,installation.shaders,log,diagnostics)
    counts={"legacy_hands_controllers":sum(bool(m.get("legacy_hands_controller")) for m in models),"legacy_preview_models":len(models),"legacy_preview_item_ids":len(ids),"material_prefab_names":len(mat_names),"material_item_ids":len(mat_ids),"material_bundle_keys":len(mat_keys),"material_source_names":len(material_records),"verified_material_shaders":sum(bool(s) for _,s in material_records)}
    folder=Path(batch)/"RUNTIME-PREVIEW";folder.mkdir()
    (folder/"MATERIAL-REVIEW.txt").write_text("\n".join(diagnostics)+"\n",encoding="utf-8")
    write_json(folder/"TARGETS.json",{"models":models,"stock_preview_frame":stock_frame,"ids":ids,"mods":details,"material_names":mat_names,"material_ids":mat_ids,"material_mods":mat_details,"material_bundle_keys":mat_keys,"material_source_evidence":material_records})
    summary=f"{sum(bool(m.get('legacy_hands_controller')) for m in models)} verified empty-base legacy Hands controllers; {len(models)} verified legacy model pairs; {len(ids)} custom item IDs; {len(mat_names)} material prefab names; {len(mat_ids)} material item IDs; {sum(bool(s) for _,s in material_records)} verified shader identities"
    row={"status":"SCAN — RUNTIME PREVIEW TARGETS","summary":summary,"counts":counts,"report":str(folder/"TARGETS.json"),"backup":None}
    if not apply or not (models or mat_names or mat_ids):return row
    b=locate_client(installation)
    if not b:
        row.update(status="REVIEW — CLIENT INTEROP NOT FOUND",summary=summary+"; no changes to game client");return row
    refs=references(b);missing=[n for n in REQUIRED if n not in refs]
    if missing:
        row.update(status="REVIEW — CLIENT BUILD REFERENCES MISSING",summary=summary+"; missing "+", ".join(missing));return row
    exe,version=dotnet10()
    if not exe:
        row.update(status="REVIEW — .NET 10 SDK REQUIRED",summary=summary+"; install the .NET 10 SDK and run the launcher again (client runtime alone cannot compile)");return row
    ensure_game_closed()
    log("Compiling isolated preview compatibility plugin against this installation's SPT 5.0 client API...")
    build=folder/"build";build.mkdir()
    for source in ("PreviewCompat.cs","MaterialCompat.cs","CategoryReference.cs","LegacyHandsGate.cs"):
        shutil.copy2(Path(__file__).parent/"runtime-client"/source,build/source)
    project(build/"PreviewCompat.csproj",refs)
    write_json(build/"global.json",{"sdk":{"version":version,"rollForward":"disable"}})
    (build/"NuGet.Config").write_text('<?xml version="1.0" encoding="utf-8"?><configuration><packageSources><clear/></packageSources></configuration>',encoding="utf-8")
    target=build/"out";env=os.environ.copy();env.update(DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1")
    try:
        opts=dict(cwd=build,capture_output=True,text=True,errors="replace",timeout=300,env=env,
                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0) if os.name=="nt" else 0)
        restored=subprocess.run([exe,"restore",str(build/"PreviewCompat.csproj"),"--configfile",str(build/"NuGet.Config"),"--nologo"],**opts)
        proc=restored
        output=restored.stdout+"\n"+restored.stderr
        if not restored.returncode:
            proc=subprocess.run([exe,"build",str(build/"PreviewCompat.csproj"),"-c","Release","-o",str(target),"--no-restore","--nologo"],**opts)
            output+="\n"+proc.stdout+"\n"+proc.stderr
        (folder/"BUILD.txt").write_text(output,encoding="utf-8")
        if proc.returncode or not (target/DLL).is_file():
            row.update(status="REVIEW — CLIENT BUILD FAILED",summary=summary+"; original client left untouched; see BUILD.txt",report=str(folder/"BUILD.txt"));return row
    except (OSError,subprocess.SubprocessError) as e:
        (folder/"BUILD.txt").write_text(str(e),encoding="utf-8")
        row.update(status="REVIEW — CLIENT BUILD FAILED",summary=summary+"; "+str(e),report=str(folder/"BUILD.txt"));return row
    # Separate client plugin only. No third-party plugin DLL or base game file is replaced.
    ensure_game_closed()
    dest=b/"plugins"/PLUGIN
    if linked(dest) or linked(dest.parent):raise ValueError("linked plugin path refused")
    stage=folder/"plugin-stage";stage.mkdir()
    shutil.copy2(target/DLL,stage/DLL)
    (stage/"targets.tsv").write_text(tsv(models,ids,details)+("C\t"+"\t".join(format(float(v),".9g") for x in stock_frame for v in x)+"\n" if stock_frame else "")+"\n".join(material_lines(mat_names,mat_ids,mat_keys)+["R\t"+n+"\t"+s for n,s in material_records])+"\n",encoding="utf-8")
    mark=stage/"README.txt"
    mark.write_text("WTT Legacy Preview Compatibility. Generated by launcher V43. To disable only this independent plugin, close SPT and remove this specific folder. No other mods need disabling. See BepInEx LogOutput.log for CHECKED/REPAIRED/REVIEW and ADS.\n",encoding="utf-8")
    dest.parent.mkdir(exist_ok=True)
    if dest.exists() and (not (dest/"README.txt").is_file() or not any("Generated by launcher "+v in (dest/"README.txt").read_text(encoding="utf-8") for v in ("V13","V14","V15","V16","V17","V18","V19","V20","V21","V22","V23","V24","V25","V26","V27","V28","V29","V30","V31","V32","V33","V34","V35","V36","V37","V38","V39","V40","V41","V42","V43"))):
        raise ValueError("unexpected existing plugin directory; no replacement attempted")
    backup=None
    temporary=dest.with_name(".preview-new-"+stamp())
    old=None
    try:
        shutil.copytree(stage,temporary)
        for p in stage.iterdir():
            if p.read_bytes()!=(temporary/p.name).read_bytes():raise ValueError("client stage verification failed")
        if dest.exists():
            if any(linked(p) for p in dest.rglob("*")):raise ValueError("linked previous client plugin refused")
            backup=installation.backups/(PLUGIN+"-"+stamp())
            backup.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(dest,backup)
            for p in dest.rglob("*"):
                if p.is_file() and p.read_bytes()!=(backup/p.relative_to(dest)).read_bytes():raise ValueError("client backup mismatch")
            old=dest.with_name(".preview-old-"+stamp())
            os.replace(dest,old)
        try:
            os.replace(temporary,dest)
            for p in stage.iterdir():
                if p.read_bytes()!=(dest/p.name).read_bytes():raise ValueError("client deployment verification failed")
        except Exception:
            if dest.exists():shutil.rmtree(dest)
            if old and old.exists():os.replace(old,dest)
            raise
        if old and old.exists():shutil.rmtree(old)
    finally:
        if temporary.exists():shutil.rmtree(temporary)
    row.update(status="INSTALLED — RUNTIME TEST REQUIRED",summary=summary+"; independent renderer, material and ADS compatibility plugin compiled and installed; no live validation",backup=str(backup) if backup else None)
    log(row["summary"]);return row
