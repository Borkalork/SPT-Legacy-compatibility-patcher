"""Local CAG/Backport dependency resolution. Never load or execute a mod DLL."""
from __future__ import annotations
import hashlib,re
from pathlib import Path
import dnfile
import managed

CAG="com.wtt.cag"
BACKPORT="com.wtt.contentbackport"

def local_guid(guid):
    return "local."+hashlib.sha256(guid.encode()).hexdigest()[:len(guid)-6]

def linked(p):
    return p.is_symlink() or getattr(p,"is_junction",lambda:False)()

def matches(version, expression):
    """Only supported exact, caret and tilde three-component ranges."""
    m=re.fullmatch(r"([~^]?)(\d+)\.(\d+)\.(\d+)",expression)
    if not m or len(version)!=3:return False
    op=m[1];low=tuple(map(int,m.groups()[1:]))
    if op=="":return version==low
    if op=="~":high=(low[0],low[1]+1,0)
    elif low[0]:high=(low[0]+1,0,0)
    elif low[1]:high=(0,low[1]+1,0)
    else:high=(0,0,low[2]+1)
    return low<=version<high

def literal_version(pe,selected):
    """Recognize the legacy metadata constructor's own Assembly.Version.ToString(3).
    No inference from file name or Forge version; reject any other construction.
    """
    expected=[
        ("ldtoken",None),("call","System.Type.GetTypeFromHandle"),
        ("callvirt","System.Type.get_Assembly"),
        ("callvirt","System.Reflection.Assembly.GetName"),
        ("callvirt","System.Reflection.AssemblyName.get_Version"),
        ("dup",None),("brtrue.s",None),("pop",None),("ldnull",None),
        ("br.s",None),("ldc.i4.3",None),("call","System.Version.ToString"),
        ("ldc.i4.0",None),("newobj","SemanticVersioning.Version..ctor"),
        ("stfld","<Version>k__BackingField")]
    matches_found=0
    for m in selected.MethodList:
        method=m.row
        if str(method.Name)!=".ctor" or not method.Rva:continue
        try:ins=managed.read_method_body_from_bytes(pe.get_data(method.Rva,65536)).instructions
        except Exception:continue
        for idx in range(len(ins)-len(expected)+1):
            seq=ins[idx:idx+len(expected)]
            if any(i.opcode.name!=op for i,(op,_) in zip(seq,expected)):continue
            try:
                token=seq[0].operand.value
                if token>>24!=2 or not 0<(token&0xffffff)<=len(managed.rows(pe,"TypeDef")):continue
                for i,(_,name) in zip(seq,expected):
                    if name is None:continue
                    token=i.operand.value
                    table={4:"Field",10:"MemberRef"}[token>>24]
                    row=managed.rows(pe,table)[(token&0xffffff)-1]
                    actual=str(row.Name)
                    if table=="MemberRef":actual=managed.fullname(row.Class.row)+"."+actual
                    if actual!=name:break
                else:
                    # Require branches to the recognized non-null/constructor instructions.
                    if seq[6].operand!=seq[10].offset or seq[9].operand!=seq[12].offset:continue
                    matches_found+=1
            except (AttributeError,IndexError,KeyError,TypeError):continue
    if matches_found!=1:return None
    assemblies=managed.rows(pe,"Assembly")
    return managed.version(assemblies[0])[:3] if len(assemblies)==1 else None

def read_record(path,targets):
    pe=dnfile.dnPE(str(path))
    if not pe.net or not any(str(r.Name).startswith("SPTarkov.") for r in managed.rows(pe,"AssemblyRef")):return None
    selected=managed.metadata_type(pe,targets);fields=managed.metadata_strings(pe,selected)
    def one(name):
        found=fields.get(name,[])
        return found[0][1] if len(found)==1 else None
    guid=one("ModGuid")
    if not guid:return None
    dep=fields.get("ModDependencies",[])
    dependencies=None if len(dep)%2 else [(dep[i][1],dep[i+1][1]) for i in range(0,len(dep),2)]
    return {"guid":guid,"spt":one("SptVersion"),"version":literal_version(pe,selected),
            "dependencies":dependencies,"path":str(path)}

def installed_records(mods,targets):
    if not mods:return []
    root=Path(mods)
    if not root.is_dir() or linked(root):return []
    records=[]
    for folder in sorted(root.iterdir()):
        if linked(folder) or not folder.is_dir():continue
        for p in sorted(folder.glob("*.dll")):
            if linked(p) or not p.is_file():continue
            try:
                row=read_record(p,targets)
                if row and row["guid"] in (BACKPORT,local_guid(BACKPORT)):records.append(row)
            except Exception:continue
    return records

def resolve_backport(record,candidates,target):
    """Resolve only the one known CAG dependency using verified installed metadata."""
    if record["guid"] not in (CAG,local_guid(CAG)):return {},[]
    wanted=[(g,r) for g,r in (record["dependencies"] or []) if g in (BACKPORT,local_guid(BACKPORT))]
    if len(wanted)!=1:raise ValueError("CAG requires one recognizable Content Backport dependency")
    old,constraint=wanted[0]
    candidates=[x for x in candidates if x["guid"] in (BACKPORT,local_guid(BACKPORT))]
    if len(candidates)!=1:raise ValueError("CAG requires exactly one installed Content Backport server DLL; missing or ambiguous")
    dest=candidates[0];v=dest.get("version")
    if v is None or not matches(v,constraint):
        raise ValueError("CAG Content Backport version not verified against "+constraint)
    if not dest.get("spt") or not matches(tuple(target[:3]),dest["spt"]):
        raise ValueError("CAG Content Backport is not declared compatible with the selected SPT release")
    new=dest["guid"]
    note=f"Verified installed Content Backport metadata: {new} version {'.'.join(map(str,v))}; CAG requires {constraint}."
    return ({old:new} if old!=new else {}),[note]

def plan(path,targets,mods,runtime=None):
    row=read_record(path,targets)
    if row is None:return {},[],False
    guid=row["guid"]
    companions={CAG:"WTT-CAG", "com.wtt.armory":"WTT-ArmoryClient", "com.wtt.legends":"WTT-LegendsClient"}
    name=next((n for g,n in companions.items() if guid in (g,local_guid(g))),None)
    notes=[]
    if name:notes.append("REVIEW original client plugin "+name+" is not retargeted by the server patcher; verify against the installed game independently.")
    if guid not in (CAG,local_guid(CAG)):return {},notes,False
    target=managed.target_version("SPTarkov.Server.Core",targets)
    if tuple(target[:3])!=(5,0,1) or not all(n in targets for n in managed.TARGETS):
        raise ValueError("Native CAG mode requires actual SPT 5.0.1 and CommonLib 4.0 target assemblies")
    from native_cag import plan as native_plan
    if row["version"]!=(1,2,0):
        raise ValueError("Native-only CAG removal is verified for original CAG 1.2.0 only")
    dependencies=row["dependencies"]
    if not dependencies or dependencies[0][0]!="com.wtt.commonlib":
        raise ValueError("CAG CommonLib dependency missing or unrecognized")
    if len(dependencies)==1:
        return {},notes+[native_plan(Path(path).parent,mods,runtime),"CAG already declares only CommonLib."],False
    if len(dependencies)!=2 or dependencies[1][0] not in (BACKPORT,local_guid(BACKPORT)) or dependencies[1][1]!="^2.0.5":
        raise ValueError("Unexpected CAG dependency metadata; no dependency removed")
    pe=dnfile.dnPE(str(path))
    if any("backport" in str(r.Name).casefold() for r in managed.rows(pe,"AssemblyRef")):
        raise ValueError("CAG references a Backport assembly; native-only repair refused")
    return {},notes+[native_plan(Path(path).parent,mods,runtime)],True
