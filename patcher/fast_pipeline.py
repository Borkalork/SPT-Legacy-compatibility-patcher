"""Bounded parallel bundle repair, reusable dependency catalogs, verified content cache."""
from __future__ import annotations
import copy,hashlib,json,os,shutil,sys,ctypes
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from binary import Asset,Bundle
from ads_port import patch as ads_patch
from shaders import Shaders,shader_catalog,full_names,patch as shader_patch
from audio_port import patch as audio_patch
from animation_tools import patch_bundle as animation_patch,target_catalog,stock_state_catalog,SHARED,game_root
from managed import discover_targets
from icon_port import patch as icon_patch,stock_catalog as icon_catalog,STOCK_PATHS
from preview_schema import catalog as schema_catalog,migrate as schema_migrate,align_script_metadata as schema_align
from runtime_targets import collect as collect_runtime_targets
from material_evidence import collect as collect_material_evidence
from bundle_guard import audit_materials, texture_index, validate as validate_bundle_materials
from optic_port import catalog as optic_catalog,patch as optic_patch,SCOPE_PATHS
from optic_migrate import gather_stock as optic_migration_catalog,migrate as optic_migrate
from magnifier_migrate import HHS, stock_catalog as magnifier_catalog, migrate_asset as magnifier_migrate, patch_combo_shaders
from universal_optics import collimator_asset
from optic_migrate import verified_role
from effect_refs import catalog as effect_catalog,patch as effect_patch,EFFECT_PATHS

def digest(b):return hashlib.sha256(b).hexdigest()
def file_digest(p):
 with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def atomic(path,data):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+".v20-tmp")
 try:
  tmp.write_bytes(data);os.replace(tmp,path)
 finally:
  if tmp.exists():tmp.unlink()
def json_bytes(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
def statkey(p):
 p=Path(p)
 if not p.is_file():return (str(p),None)
 st=p.stat();return (str(p),st.st_size,st.st_mtime_ns,st.st_ctime_ns)

class BatchResources:
 """Reuse only while dependency file identities are unchanged, scoped to one run."""
 def __init__(self):self._items={};self._hash={}
 def fingerprint(self,paths):
  result=[]
  for p in paths:
   p=Path(p);k=statkey(p)
   if k not in self._hash:
    self._hash[k]=file_digest(p) if k[1] is not None else None
    if statkey(p)!=k:raise ValueError("Dependency changed while reading: "+str(p))
   result.append((str(p),self._hash[k]))
  return result
 def get(self,kind,paths,build,log):
  fp=self.fingerprint(paths);key=(kind,tuple(fp))
  if key not in self._items:self._items[key]=build()
  else:log("Reusing "+kind+" catalog")
  return self._items[key],fp
 def shaders(self,shader,custom,log):
  def build():
   notes=[];eng=Shaders(shader,[],notes.append);return eng,notes
  (base,notes),fp=self.get("base shader",[shader],build,log)
  for n in notes:log(n)
  engine=copy.copy(base);engine.custom={}
  for p in custom:
   try:
    (cats,_),cfp=self.get("custom shader",[p],lambda:(shader_catalog(p.read_bytes()),None),log)
    engine.custom.update(cats);fp+=cfp;log("Indexed custom shaders: "+p.name)
   except Exception as e:
    log("REVIEW custom shader catalog "+p.name+": "+str(e));fp+=self.fingerprint([p])
  return engine,fp
 def animations(self,shader,legacy,log):
  root=game_root(shader)
  paths=[root/rel for rel in SHARED] if root else []
  if root:paths += [root/"assets/content/weapons/animations"/n for n in ("spirit_animations.bundle","simple_animations.bundle")]
  old=game_root(legacy)
  if old:paths += [old/rel for rel in SHARED]
  def build():
   target,notes=target_catalog(shader);stock,snotes=stock_state_catalog(shader,target)
   orig,lnotes=target_catalog(legacy,legacy=True) if legacy else ({},[])
   return (target,orig,stock,notes+snotes+lnotes)
  return self.get("animation",paths,build,log)
 def icons(self,shader,log):
  root=game_root(shader)
  paths=[root/rel for rel in STOCK_PATHS] if root else []
  def build():
   angles,notes=icon_catalog(root);schemas,snotes=schema_catalog(root);return angles,schemas,notes+snotes
  return self.get("preview camera and schema",paths,build,log)
 def effects(self,shader,log):
  root=game_root(shader)
  paths=[root/rel for rel in (*STOCK_PATHS,*EFFECT_PATHS)] if root else []
  return self.get("effect references",paths,lambda:effect_catalog(root),log)
 def optics(self,shader,log):
  root=game_root(shader)
  paths=[root/rel for rel in (*SCOPE_PATHS,HHS)] if root else []
  def build():
   refs,notes=optic_catalog(root)
   try:
    from fixed_scope_migrate import catalog as discrete_catalog
    migration=discrete_catalog(root)
    if migration:
     refs["__discrete_migration__"]=migration
     notes.append("Verified current local discrete optic component migration and OpticLens shader reference.")
    else:notes.append("REVIEW discrete optic migration: verified local Elcan reference unavailable.")
   except Exception as e:notes.append("REVIEW discrete optic migration catalog: "+str(e))
   try:
    if root:refs["__magnifier__"]=magnifier_catalog(root);notes.append("Verified local HHS-1 magnifier component and lens material reference.")
   except Exception as e:notes.append("REVIEW magnifier catalog: "+str(e))
   return refs,notes
  return self.get("optic schemas",paths,build,log)
 def server(self,paths,log):
  # Server assembly inspection remains read-only; key by actual file identity.
  key=("server",tuple(statkey(p) for p in paths))
  if key not in self._items:
   notes=[];self._items[key]=(discover_targets(paths,notes.append),notes)
  else:log("Reusing server assembly catalog")
  return self._items[key]

def cache_context(version,options,fingerprints):
 return digest(json_bytes([version,options,fingerprints]))
def cache_path(directory,source):
 return Path(directory)/(digest(str(Path(source).resolve()).casefold().encode())+".json")
def load_cache(directory,source,context):
 if not directory:return {}
 try:
  p=cache_path(directory,source)
  if p.stat().st_size>64*1024*1024:return {}
  doc=json.loads(p.read_text(encoding="utf-8"))
  if doc.get("context")==context and isinstance(doc.get("entries"),dict):return doc["entries"]
 except (OSError,ValueError,TypeError):pass
 return {}
def save_cache(directory,source,context,entries):
 if directory:atomic(cache_path(directory,source),json_bytes({"context":context,"entries":entries}))

def available_memory():
 try:
  if os.name=="nt":
   class M(ctypes.Structure):
    _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ("total","avail","total_page","avail_page","total_virtual","avail_virtual","extended")]
   m=M();m.length=ctypes.sizeof(m)
   if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):return int(m.avail)
  else:
   mem=os.sysconf("SC_AVPHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")
   for limit,usage in (("/sys/fs/cgroup/memory.max","/sys/fs/cgroup/memory.current"),("/sys/fs/cgroup/memory/memory.limit_in_bytes","/sys/fs/cgroup/memory/memory.usage_in_bytes")):
    try:mem=min(mem,int(Path(limit).read_text())-int(Path(usage).read_text()))
    except (OSError,ValueError):pass
   return mem
 except Exception:pass
 return 0

def choose_workers(jobs):
 if len(jobs)<4:return 1
 cores=os.cpu_count() or 2
 try:cores=min(cores,len(os.sched_getaffinity(0)))
 except AttributeError:pass
 maximum=max(Path(j[1]).stat().st_size for j in jobs)
 # Conservative estimate includes compressed/uncompressed buffers, UnityPy,
 # analysis and rebuild. Large input bundles retain serial processing.
 per=768*1024**2+maximum*24
 avail=available_memory()
 memory_workers=max(1,(avail-3*1024**3)//per) if avail else 1
 return max(1,min(4,cores-1,memory_workers,len(jobs)))

_CONFIG=None
def init_worker(config):
 global _CONFIG
 _CONFIG=config

def bundle_job(job,config=None):
 """Pure source read; optional output only into private staging folder."""
 cfg=config if config is not None else _CONFIG
 key,path,depkeys,cached=job
 blob=Path(path).read_bytes();source_hash=digest(blob)
 if cached and cached.get("digest")==source_hash and cached.get("dependencies")==depkeys:
  entry=cached.get("entry")
  if isinstance(entry,dict) and entry.get("key")==key and entry.get("status") in ("unchanged","skipped") and not any(entry.get(n,0) for n in ("shader_count","audio_count","animation_remaps","animation_normalized","ads_controllers","icon_repairs","effect_count","optic_count")) and not entry.get("add_shader") and not entry.get("add_dependencies"):
   return dict(entry),None,cached,True
 preview_targets=[];material_evidence=[];notes=[];texture_owners=[];texture_external_refs=[];texture_refs_checked=0;audio_preserved=0;guard_rejected=False;ns=na=ar=an=au=ic=ik=fx=op=ads=0;has_controller=False;ads_dormant=False;status="unchanged";add=False;extra_deps=set()
 result=blob;safe_cache=True;graph=cfg.get("graph",{}).get(key,{})
 try:
  z=Bundle(blob)
  if z.revision.startswith("6000."):
   # Current engine bundles need no old schema rewrite, but verified custom
   # weapon frames still belong in the preview target list.
   if cfg.get("icons",True):
    from universal_optics import inspect
    _,targets=inspect(blob,True);preview_targets.extend(targets)
   notes.append("Current Unity 6 bundle retained; preview targets checked read-only.")
  elif not z.revision.startswith(("2019.4.","2022.3.")):
   notes.append("REVIEW bundle engine "+z.revision+" not supported for rewriting");status="skipped"
  else:
   f=z.files();allchanges={};added_shader=False
   resources={n:b for n,b in f if n.endswith(".resource")}
   for name,bb in f:
    if name.endswith((".resource",".resS")):continue
    a=Asset(bb)
    if a.version not in (21,22):
     notes.append("REVIEW serialized version "+str(a.version));continue
    if cfg.get("icons",True):
     try:
      preview_targets.extend(collect_runtime_targets(a,graph.get("scripts",{})))
     except Exception as e:notes.append("REVIEW runtime preview identity: "+str(e))
    combo=False
    stock_combo=cfg.get("optic_refs",{}).get("__magnifier__")
    if stock_combo and cfg.get("shader") and all(x in bb for x in (b"ScopeData",b"ScopeCameraData",b"ScopeEffectsData",b"CollimatorSight")):
     try:
      migrated,n=magnifier_migrate(a,stock_combo,notes)
      if n:
       a=Asset(migrated);combo=True;op+=n
       if cfg["apply"]:allchanges[name]=migrated
       if HHS not in depkeys:extra_deps.add(HHS)
     except Exception as e:notes.append("REVIEW magnifier graph skipped: "+str(e));safe_cache=False
    collimator=False
    if cfg.get("shader") and b"CollimatorSight" in bb and not combo and a.tree:
     try:
      roles={r[0] for o in a.objects if o.cls==114 for r in [verified_role(a,o)] if r}
      collimator="CollimatorSight" in roles and not roles.intersection({"ScopeData","OpticSight","OpticSettings"})
      if collimator and stock_combo:
       migrated,n=collimator_asset(a,stock_combo,cfg["shader"],notes)
       if n:
        a=Asset(migrated);op+=n
        if cfg["apply"]:allchanges[name]=migrated
     except Exception as e:notes.append("REVIEW collimator graph skipped: "+str(e));safe_cache=False
    edits={};new_external=None
    has_controller|=any(o.cls==91 for o in a.objects)
    engine=None
    if cfg["shader"]:
     try:
      engine=copy.copy(cfg["shader"])
      engine.custom={**engine.custom,**graph.get("shader_catalog",{})}
      se={};count,new_external=(patch_combo_shaders if combo or collimator else shader_patch)(a,blob,engine,se,notes);edits.update(se);ns+=count
      if count:added_shader=True
     except Exception as e:
      if combo:raise ValueError("magnifier shader repair rejected: "+str(e)) from e
      notes.append("REVIEW shader patch skipped: "+str(e));new_external=None;safe_cache=False
    try:
     material_evidence.extend(collect_material_evidence(a,engine,edits,full_names(blob) if engine and a.shaders() else None))
     texture_refs_checked+=audit_materials(a,name,graph,notes)
     owned,refs=texture_index(a,name);texture_owners.extend(owned);texture_external_refs.extend(refs)
    except Exception as e:notes.append("REVIEW material evidence: "+str(e));safe_cache=False
    if cfg["audio"]:
     ae={};preserved_pcm=set()
     try:
      count,rs=audio_patch(a,resources,ae,notes,scan=not cfg["apply"],
       bank_pairs=graph.get("pairs",{}).get(name,()),delegated=graph.get("delegated",{}).get(name,()),
       external_scripts=graph.get("scripts",{}),blocked_bodies=graph.get("blocked",{}).get(name,()),preserved_pcm=preserved_pcm)
      audio_preserved+=len(preserved_pcm)
      if any(pid in edits for pid in ae):raise ValueError("conflicting asset object edits")
      if any(rn in allchanges for rn in rs):raise ValueError("multiple serialized files modify same resource")
      edits.update(ae);na+=count;allchanges.update(rs)
     except Exception as e:notes.append("REVIEW audio patch skipped: "+str(e));safe_cache=False
    if cfg.get("icons",True):
     try:
      ie={};n,c=icon_patch(a,ie,notes,cfg.get("icon_stock",[]),graph.get("scripts",{}),scan=not cfg["apply"])
      if any(pid in edits for pid in ie):raise ValueError("conflicting icon asset edits")
      edits.update(ie);ic+=n;ik+=c
     except Exception as e:notes.append("REVIEW icon scan skipped: "+str(e));safe_cache=False
    if cfg.get("effect_refs"):
     try:
      ee=dict(edits)
      n=effect_patch(a,ee,notes,cfg["effect_refs"],cfg.get("effect_objects",{}),graph.get("scripts",{}))
      if n:edits=ee;fx+=n
     except Exception as e:notes.append("REVIEW effect patch skipped: "+str(e));safe_cache=False
    if edits and cfg["apply"]:allchanges[name]=a.rebuild(edits,new_external)
    if cfg.get("icons",True) and cfg.get("preview_schemas"):
     # Apply schema migration after ordinary component edits so camera,
     # audio and shader changes can be retained. Keep other successful
     # repairs even if schema migration is rejected by verification.
     try:
      prior=allchanges.get(name,bb)
      preview_asset=Asset(prior) if prior is not bb else a
      migrated,n=schema_migrate(preview_asset,cfg["preview_schemas"],notes,graph.get("scripts",{}),scan=not cfg["apply"])
      if n:
       ic+=n
       if cfg["apply"]:allchanges[name]=migrated
      # In V11 the type tree was migrated but MonoScript's old property
      # hash was retained. Complete this exact stock metadata identity.
      if cfg["apply"]:
       current=Asset(migrated) if migrated is not prior else preview_asset
       aligned,m=schema_align(current,cfg["preview_schemas"],notes)
       if m:allchanges[name]=aligned;ic+=m
      elif not n:
       _,m=schema_align(preview_asset,cfg["preview_schemas"],notes,scan=True);ic+=m
     except Exception as e:notes.append("REVIEW preview schema migration skipped: "+str(e));safe_cache=False
    if cfg.get("icons",True):
     try:
      prior=allchanges.get(name,bb)
      current=Asset(prior) if prior is not bb else a
      updated,n=optic_patch(current,cfg.get("optic_refs",{}),notes,graph.get("scripts",{}),scan=not cfg["apply"])
      if n:
       op+=n
       if cfg["apply"]:allchanges[name]=updated
     except Exception as e:notes.append("REVIEW optic repair skipped: "+str(e));safe_cache=False
     try:
      prior=allchanges.get(name,bb)
      current=Asset(prior) if prior is not bb else a
      updated,n,dependency=optic_migrate(current,cfg.get("optic_refs",{}).get("__discrete_migration__"),notes,scan=not cfg["apply"])
      if n:
       op+=n
       # Exact old components have just been migrated, superseding the
       # earlier same-class-only review messages for these roles.
       notes[:]=[m for m in notes if not (m.startswith(("REVIEW optic ScopeData:","REVIEW optic ScopeCameraData:","REVIEW optic ScopeEffectsData:","REVIEW optic OpticSight:")) and "no exact current same-class schema" in m)]
       if dependency and dependency not in depkeys:extra_deps.add(dependency)
       if cfg["apply"]:allchanges[name]=updated
     except Exception as e:notes.append("REVIEW discrete optic migration skipped: "+str(e));safe_cache=False
   if ns or na or ic or fx or op:
    if cfg["apply"]:
     if not allchanges:raise ValueError("expected changes, no rebuilt files")
     result=z.rebuild(allchanges);status="rebuilt and validated"
    else:status="conversion available"
    if added_shader and "shaders" not in depkeys:add=True;notes.append("Add base-game shaders dependency")
 except Exception as e:
  status="skipped safely";notes.append("REVIEW "+str(e));ns=na=ic=fx=op=0;result=blob;add=False;extra_deps.clear();safe_cache=False
 if cfg["animation"] and (has_controller or "container" in Path(key).name.lower()) and status not in ("skipped safely","skipped"):
  try:
   # Reuse the already-decompressed UnityFS archive unless the first pass changed it.
   converted,info=animation_patch(result,cfg["target"],cfg["legacy"],scan=not cfg["apply"],stock=cfg["stock"],parsed=z if result is blob else None,custom=graph.get("clips",{}),normalize="container" in Path(key).name.lower(),external_objects=graph.get("objects",{}),external_scripts=graph.get("scripts",{}))
   ar=info["remapped"];an=info["normalized"];au=info["unresolved"];notes.extend(info["notes"])
   if cfg["apply"] and converted!=result:result=converted;status="rebuilt and validated"
   elif not cfg["apply"] and (ar or an):status="conversion available"
  except Exception as e:notes.append("REVIEW animation pass skipped: "+str(e));au+=1;safe_cache=False
 if cfg["animation"] and has_controller and status not in ("skipped safely","skipped"):
  try:
   converted,ads,ads_dormant=ads_patch(result,notes,scan=not cfg["apply"],parsed=z if result is blob else None)
   if cfg["apply"] and ads:result=converted;status="rebuilt and validated"
   elif ads:status="conversion available"
  except Exception as e:notes.append("REVIEW ADS controller pass skipped: "+str(e));safe_cache=False
 if cfg["apply"] and result!=blob:
  try:
   mat_total,tex_total=validate_bundle_materials(blob,result,cfg)
   notes.append(f"INTEGRITY VERIFIED: {mat_total} original materials and {tex_total} texture objects preserved in changed CABs.")
  except Exception as e:
   notes.append("REVIEW MATERIAL INTEGRITY REJECTED; retained original entire bundle: "+str(e))
   status="skipped safely";guard_rejected=True;safe_cache=False
   result=blob;ns=na=ar=an=ic=fx=op=ads=0;add=False;extra_deps.clear()
   # Evidence gathered from rejected edits must not authorize runtime shaders.
   material_evidence=[];preview_targets=[];ads_dormant=False
 entry=dict(texture_owners=texture_owners,texture_external_refs=texture_external_refs,texture_refs_checked=texture_refs_checked,material_guard_rejected=guard_rejected,key=key,status=status,ads_controllers=ads,ads_dormant=ads_dormant and len(preview_targets)==1 and bool(preview_targets[0].get("has_aim_marker")),preview_targets=preview_targets,material_evidence=material_evidence,shader_count=ns,optic_shader_schema_repairs=min(ns,sum(n.startswith("OPTIC SCHEMA VERIFIED ") for n in notes)),audio_count=na,audio_preserved=audio_preserved,effect_count=fx,optic_count=op,animation_remaps=ar,animation_normalized=an,animation_unresolved=au,icon_repairs=ic,icons_checked=ik,notes=notes,add_shader=add,add_dependencies=sorted(extra_deps))
 staged=None
 if cfg["apply"] and result!=blob:
  staged=Path(cfg["overlay"])/key;atomic(staged,result)
  entry.update(original_sha256=source_hash,converted_sha256=digest(result))
 # Cache only unchanged, repeatable results. Never assume a conversion is idempotent.
 rec=None
 if safe_cache and status in ("unchanged","skipped") and not staged and not (ns or na or ar or an or ads or ic or fx or op or add):
  rec={"digest":source_hash,"dependencies":depkeys,"entry":entry}
 return entry,str(staged) if staged else None,rec,False

def iter_jobs(jobs,config,log,workers=None):
 workers=choose_workers(jobs) if workers is None else max(1,min(4,workers))
 log(f"Bundle workers: {workers}; unchanged content will use verified scan cache.")
 if workers==1:
  for j in jobs:yield bundle_job(j,config)
  return
 done=0
 try:
  # Spawn on Windows and Linux, avoiding inherited GUI state.
  with ProcessPoolExecutor(max_workers=workers,mp_context=get_context("spawn"),initializer=init_worker,initargs=(config,)) as pool:
   # Bounded in-flight work; preserve deterministic report ordering.
   pending={}
   for i in range(min(len(jobs),workers*2)):pending[i]=pool.submit(bundle_job,jobs[i])
   for i in range(len(jobs)):
    value=pending.pop(i).result()
    nxt=i+workers*2
    if nxt<len(jobs):pending[nxt]=pool.submit(bundle_job,jobs[nxt])
    done=i+1;yield value
 except Exception as e:
  log("Parallel worker unavailable; retrying remaining bundle(s) serially: "+str(e))
  for j in jobs[done:]:yield bundle_job(j,config)
