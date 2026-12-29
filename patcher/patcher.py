from __future__ import annotations
import argparse,datetime,hashlib,json,os,queue,shutil,sys,threading,traceback
from pathlib import Path
from binary import Asset,Bundle
from shaders import Shaders,patch as shader_patch
from audio_port import patch as audio_patch
from managed import discover_targets,convert_dll,TARGETS
from server_bundle import candidate_paths
import quest_migration as qm
import ads_template
import category_migration
from review_flags import review_counts
from quest_repair import run_quest_only
VERSION='0.44.0-beta'
# Invalidate old asset scan cache because V38 adds verified simple-model identities and preview updates.
ASSET_CACHE_VERSION='0.38.0'
from animation_tools import patch_bundle as animation_patch, target_catalog, stock_state_catalog, run_animations
from conflicts import run_conflicts
from dependency_scan import graph_scan
from fast_pipeline import BatchResources,cache_context,load_cache,save_cache,iter_jobs,choose_workers
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp():return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
def inside(child,parent):
 try:child.resolve().relative_to(parent.resolve());return True
 except ValueError:return False
def reject_links(root):
 for path in root.rglob('*'):
  if path.is_symlink() or getattr(path,'is_junction',lambda:False)():raise ValueError('symlink/junction not supported: '+str(path))
def manifest_file(root):
 p=root/'bundles.json'
 if not p.is_file():raise ValueError('Choose the server mod folder directly containing bundles.json, not the ZIP or SPT root.')
 return p
def read_manifest(root):
 d=json.loads(manifest_file(root).read_text(encoding='utf-8-sig'))
 entries=d.get('manifest')
 if not isinstance(entries,list) or not entries:raise ValueError('unsupported bundles.json structure')
 files={}
 for e in entries:
  k=e['key']
  if not isinstance(k,str) or not k or '\\' in k:raise ValueError('invalid bundle key')
  p=root/'bundles'/k
  if Path(k).is_absolute() or '..' in Path(k).parts or not inside(p,root/'bundles'):raise ValueError('unsafe bundle path '+k)
  if k in files:raise ValueError('duplicate bundle key '+k)
  if not isinstance(e.get('dependencyKeys'),list):raise ValueError('invalid dependency list '+k)
  files[k]=p
 return d,entries,files
def write_atomic(path,b):
 temp=path.with_name(path.name+'.spt50-tmp')
 try:
  temp.write_bytes(b)
  os.replace(temp,path)
 finally:
  if temp.exists():temp.unlink()
def report_text(r):
 s=['SPT 5.0 LOCAL PATCHER '+VERSION,'Mode: '+r['mode'],'Input: '+r['input'],'Output: '+str(r.get('output')),'Status: '+r.get('status','INCOMPLETE'),'','Summary: '+json.dumps(r['counts'],ensure_ascii=False),'', 'IMPORTANT: Static validation only. This tool does not run Tarkov, guarantee TCF recognition, or rebuild unsupported shaders/client DLLs. Review warnings before installation.','']
 if r['counts'].get('review_entries'):
  counts=r['counts']
  s.extend([f"Bundles with review flags: {counts['review_entries']}",
    f"  Integrity guard blocked edits: {counts.get('review_blocked_bundles',0)}",
    f"  Only preserved non-stock icon camera: {counts.get('review_preserved_icon_bundles',0)}",
    f"  Other static review flags: {counts.get('review_other_bundles',0)}",
    "These categories are mutually exclusive; none establishes a live game defect.",""])
 for a in r.get('dlls',[]):
  s.extend(['DLL '+a['file']+' — '+a['status'],*('  '+n for n in a['notes']),''])
 for n in r.get('global_notes',[]):s.append(n)
 q=r.get('quest_migration')
 if q:
  s.extend(['','CUSTOM QUEST MIGRATION',f"Quest files checked: {q['files_checked']}; quests checked: {q['quests_checked']}; quests needing migration: {q['quests_to_migrate']}; fields to add: {q['fields_to_add']}"])
  if r.get('quest_backup'):s.append('Original quest JSON backup: '+r['quest_backup'])
  for f in q['files']:
   for change in f['changes']:s.append(f"  {f['path']} | {change['id']} | add: "+', '.join(change['added_fields']))
  for error in q['errors']:s.append('  REVIEW '+error)
 for a in r.get('bundles',[]):
  if a['notes'] or a['shader_count'] or a['audio_count'] or a.get('icon_repairs') or a.get('effect_count') or a.get('optic_count'):
   s.extend(['',a['key']+' — '+a['status'],*('  '+x for x in a['notes'])])
 return '\n'.join(s)+'\n'
def run(mod,shaderfile,commonfile,outparent,apply=False,local_identity=True,do_shader=True,do_audio=True,serverdir=None,only=None,log=print,do_animation=True,legacy_root=None,progress=None,resources_cache=None,cache_dir=None,force_copy=True,workers=None,server_path=None,installed_mods_dir=None):
 root=Path(mod).resolve();shaderfile=Path(shaderfile).resolve() if shaderfile else None;outparent=Path(outparent).resolve()
 if not root.is_dir():raise ValueError('mod folder does not exist')
 if inside(outparent,root) or any(p.name.lower()=='mods' for p in [outparent,*outparent.parents]):raise ValueError('Choose an output/report directory outside the input folder and live mods directory.')
 from epic_compat import is_epic, run as run_epic
 if is_epic(root):
  return run_epic(root,shaderfile,commonfile,outparent,apply=apply,serverdir=server_path or serverdir,log=log,optics=only!=set() and do_shader)
 reject_links(root)
 original,entries,files=read_manifest(root)
 missing=[k for k,p in files.items() if not p.is_file()]
 runfolder=outparent/(root.name+'-SPT50-'+stamp())
 runfolder.mkdir(parents=True,exist_ok=False)
 copy=runfolder/root.name if apply else None
 overlay=runfolder/'bundle-stage'
 shared=resources_cache or BatchResources()
 r={'version':VERSION,'input':str(root),'output':str(copy) if copy else None,'mode':'APPLY' if apply else ('SERVER CHECK' if only==set() else 'SCAN'),'status':'INCOMPLETE','counts':{'manifest_bundles':len(files),'processed':0,'changed_bundles':0,'shader_refs':0,'audio_clips':0,'dlls_changed':0,'review_entries':0},'global_notes':[],'dlls':[],'bundles':[]}
 def save():
  write_atomic(runfolder/'REPORT.json',json.dumps(r,indent=2,ensure_ascii=False).encode())
  write_atomic(runfolder/'REPORT.txt',report_text(r).encode('utf-8'))
 def warn(s):r['global_notes'].append('REVIEW '+s);log('REVIEW '+s)
 try:
  log(f'{r["mode"]}: {root.name} ({len(files)} manifest entries)')
  if missing:
   warn(f'{len(missing)} manifest asset files missing: '+', '.join(missing[:20]))
   if apply:raise ValueError('Input mod incomplete; no output copy made.')
  if not (root/'db').is_dir():warn('No db folder found. This is not a complete WTT server mod.')
  declared_keys={k.casefold() for k in files}
  undeclared=sorted(str(p.relative_to(root/'bundles')).replace(os.sep,'/') for p in (root/'bundles').rglob('*') if p.is_file() and p.suffix.lower()=='.bundle' and str(p.relative_to(root/'bundles')).replace(os.sep,'/').casefold() not in declared_keys)
  r['counts']['undeclared_bundles']=len(undeclared)
  if undeclared:warn(f'{len(undeclared)} undeclared bundle file(s), preserved but not patched: '+', '.join(undeclared[:20]))

  quest_changes=[]
  if only!=set():
   quest_changes,quest_info=qm.plan(root);r['quest_migration']=quest_info
   r['counts'].update({('quest_'+k):quest_info[k] for k in ('files_checked','quests_checked','files_to_change','quests_to_migrate','fields_to_add')})
   if quest_info['found']:log(f"Custom quests: {quest_info['quests_checked']} checked, {quest_info['quests_to_migrate']} need migration.")
   for error in quest_info['errors']:warn('Quest migration: '+error)
   if apply and quest_info['errors']:raise ValueError('Unresolved custom quest schema errors; no output copy made.')
  category_changes=[]
  if only!=set():
   paths=category_migration.candidate_paths(serverdir,root)
   reference=category_migration.live_reference_path(serverdir)
   (stock_categories,category_ref_notes),_=shared.get("SPT 5.0 item categories",paths+list(reference or ()),lambda:category_migration.catalog(paths,reference),log)
   category_changes,category_notes,category_count,category_candidates=category_migration.plan(root,stock_categories,files)
   r['counts'].update(item_categories=category_count,item_category_files_changed=len(category_changes),legacy_mg_candidates=category_candidates,item_categories_unresolved=max(0,category_candidates-category_count))
   if category_candidates or category_count:
    r['global_notes'].extend(category_ref_notes)
    for n in category_ref_notes:log(n)
   r['global_notes'].extend(category_notes)
   for n in category_notes:log(n)
  nested_dlls=[str(p.relative_to(root)) for p in root.rglob('*.dll') if p.parent!=root]
  if nested_dlls:warn('Nested DLLs copied unchanged (not validated): '+', '.join(nested_dlls[:30]))
  base_keys=None
  if shaderfile and shaderfile.is_file():
   win=shaderfile.parent/'Windows.json'
   if win.exists():
    base=json.loads(win.read_text(encoding='utf-8-sig'));base_keys=set(base);unresolved=sorted({d for e in entries for d in e['dependencyKeys'] if d not in files and d not in base})
    if unresolved:warn('Manifest dependencies absent in the selected game: '+', '.join(unresolved[:80]))
    else:log('All declared dependency names exist in the mod or game manifest.')
  shader_engine=None;dependency_fingerprints=shared.fingerprint([manifest_file(root)]);cache_ok=True
  if do_shader and only!=set():
   try:
    if not shaderfile or not shaderfile.is_file():raise ValueError('select the SPT 5.0 base-game shaders file')
    custom=[p for k,p in files.items() if 'shader' in Path(k).name.lower() and p.is_file()]
    def shader_log(message):
     nonlocal cache_ok
     if message.startswith('REVIEW '):
      cache_ok=False;warn(message.removeprefix('REVIEW '))
     else:log(message)
    shader_engine,fp=shared.shaders(shaderfile,custom,shader_log)
    dependency_fingerprints.extend(fp)
   except Exception as e:warn('Shader conversion disabled: '+str(e));cache_ok=False
  anim_target={};anim_legacy={};anim_stock={}
  if do_animation and only!=set():
   (anim_target,anim_legacy,anim_stock,anotes),fp=shared.animations(shaderfile,legacy_root,log)
   dependency_fingerprints.extend(fp)
   r['global_notes'].extend(anotes)
   for n in anotes:log(n)
   # Missing input is fingerprinted; parsing failures are retried, not cached.
   if any(n.startswith('REVIEW') and 'dependency not found' not in n for n in anotes):cache_ok=False
  graph={};icon_stock=[];preview_schemas={};effect_refs={};effect_objects={};optic_refs={}
  if only!=set():
   log('Checking declared bundle dependencies and icon cameras...')
   graph,fp,gnotes,gok=graph_scan(entries,files,shared,log,audio=do_audio)
   dependency_fingerprints.extend(fp);r['global_notes'].extend(gnotes);cache_ok=cache_ok and gok
   (icon_stock,preview_schemas,inotes),fp=shared.icons(shaderfile,log)
   dependency_fingerprints.extend(fp);r['global_notes'].extend(inotes)
   for n in inotes:log(n)
   (effect_refs,effect_objects,fxnotes),fp=shared.effects(shaderfile,log)
   dependency_fingerprints.extend(fp);r['global_notes'].extend(fxnotes)
   for n in fxnotes:log(n)
   (optic_refs,onotes),fp=shared.optics(shaderfile,log)
   dependency_fingerprints.extend(fp);r["global_notes"].extend(onotes)
   for n in onotes:log(n)
  r['counts'].update(effect_refs=0,optic_repairs=0,animation_remaps=0,animation_normalized=0,ads_controllers=0,ads_templates=0,ads_template_files_changed=0,animation_unresolved=0,icon_repairs=0,icons_checked=0)
  targetpaths=[]
  if commonfile and Path(commonfile).is_file():targetpaths.append(Path(commonfile))
  try:
   def discovery_log(message):
    r['global_notes'].append(message);log(message)
   targetpaths.extend(candidate_paths(root,shaderfile,commonfile,server_path or serverdir,TARGETS,log=discovery_log))
  except Exception as ex:warn('Server dependency path: '+str(ex))
  targets,target_notes=shared.server(targetpaths,log)
  for msg in target_notes:log(msg)
  r['global_notes'].extend(target_notes)
  r['target_assemblies']=sorted(targets)
  log('Target assemblies found: '+', '.join(sorted(targets)))
  if not any(n.startswith('SPTarkov.') for n in targets):warn('Actual SPT server assemblies not located. V38 checks the game root and SPT.Server shortcut as well as SPT_Runtime. If necessary select the actual shortcut, server EXE, DLL or folder in Advanced settings. CommonLib-only evidence cannot verify most legacy API calls.')
  if not targets:warn('Target dependency assemblies could not be verified; server DLL changes will be skipped.')
  # CAG native-only mode checks actual SPT database before removing stale metadata.
  # External inputs locate the mods directory via the selected CommonLib, not guesses.
  from dependency_identity import plan as dependency_plan
  mods=Path(installed_mods_dir) if installed_mods_dir else next((p for p in [root,*root.parents,*(Path(commonfile).resolve().parents if commonfile else ())] if p.name.casefold()=="mods"),None)
  dllchanges={}
  for d in sorted(root.glob('*.dll')):
   try:
    aliases,dependency_notes,remove_backport=dependency_plan(d,targets,mods,serverdir or server_path)
    changed,notes=convert_dll(d,targets,local_identity,dependency_aliases=aliases,remove_backport=remove_backport)
    notes=dependency_notes+notes
    if changed!=d.read_bytes():dllchanges[d.name]=changed;status='validated metadata update' if apply else 'metadata update available'
    else:status='already current'
   except Exception as e:notes=['REVIEW '+str(e)];status='not changed'
   r['dlls'].append(dict(file=d.name,status=status,notes=notes));log(d.name+': '+status+' — '+('; '.join(notes[-3:])))
  if not r['dlls']:warn('No root server DLL found.')
  if apply:
   if progress:progress(0,len(entries),"Checking bundles before staging")
   if not r['dlls'] or any(x['status']=='not changed' for x in r['dlls']):
    failures=[x['file']+': '+('; '.join(x['notes'])) for x in r['dlls'] if x['status']=='not changed']
    raise ValueError('Server DLL compatibility not established; no copy made. '+(' | '.join(failures) or 'No root server DLL was found.')+' | Verified local assemblies: '+(', '.join(sorted(targets)) or 'none'))
   if only is not None:raise ValueError('test filter cannot apply to a production folder')
  r['counts']['dlls_changed']=len(dllchanges)
  manifest_changed=False;staged_files={};new_cache={}
  # Even review-only stable results retain their diagnostics, not a false "fixed" label.
  context=cache_context(ASSET_CACHE_VERSION,[bool(shader_engine),do_audio,do_animation,apply],dependency_fingerprints)
  use_cache=cache_dir if cache_ok and only is None else None
  old_cache=load_cache(use_cache,root,context)
  jobs=[(e['key'],str(files[e['key']]),list(e['dependencyKeys']),old_cache.get(e['key'])) for e in entries if (only is None or e['key'] in only) and files[e['key']].exists()]
  config={"shader":shader_engine,"audio":do_audio,"animation":do_animation and only!=set(),"target":anim_target,"legacy":anim_legacy,"stock":anim_stock,"overlay":str(overlay),"apply":apply,"graph":graph,"icon_stock":icon_stock,"preview_schemas":preview_schemas,"effect_refs":effect_refs,"effect_objects":effect_objects,"optic_refs":optic_refs,"icons":only!=set()}
  worker_count=choose_workers(jobs) if workers is None else max(1,min(4,workers))
  r['counts'].update(cache_hits=0,workers=worker_count,texture_refs_checked=0,material_guard_rejections=0,audio_preserved=0,optic_shader_schema_repairs=0)
  bykey={e['key']:e for e in entries}
  for index,(entry,staged,rec,hit) in enumerate(iter_jobs(jobs,config,log,workers=worker_count),1):
   ic=entry.get('icon_repairs',0);k=entry['key'];ns=entry['shader_count'];na=entry['audio_count'];ar=entry['animation_remaps'];an=entry['animation_normalized'];au=entry['animation_unresolved'];status=entry['status'];notes=entry['notes']
   if progress and only is None:progress(index,len(jobs),k+(' (cached)' if hit else ''))
   if hit:r['counts']['cache_hits']+=1
   if rec:new_cache[k]=rec
   proposed=set(entry.get('add_dependencies',[]))|({'shaders'} if entry.get('add_shader') else set())
   unknown=proposed-set(files)-(base_keys or set())
   if base_keys is not None and unknown:
    # Do not commit a bundle that introduced an undeclared/unavailable dependency.
    if staged:Path(staged).unlink();staged=None
    entry.update(status='skipped safely',material_guard_rejected=True,add_shader=False,add_dependencies=[],shader_count=0,optic_shader_schema_repairs=0,audio_count=0,animation_remaps=0,animation_normalized=0,ads_controllers=0,icon_repairs=0,effect_count=0,optic_count=0,preview_targets=[],material_evidence=[])
    status=entry['status'];ns=na=ar=an=ic=0;notes.append('REVIEW BUNDLE INTEGRITY REJECTED: dependency absent from local game/mod manifest: '+', '.join(sorted(unknown)))
    new_cache.pop(k,None)
   r['counts']['texture_refs_checked']+=entry.get('texture_refs_checked',0)
   r['counts']['optic_shader_schema_repairs']+=entry.get('optic_shader_schema_repairs',0)
   r['counts']['audio_preserved']+=entry.get('audio_preserved',0)
   r['counts']['material_guard_rejections']+=int(entry.get('material_guard_rejected',False))
   if entry.get('add_shader') and 'shaders' not in bykey[k]['dependencyKeys']:
    bykey[k]['dependencyKeys'].append('shaders');manifest_changed=True
   for dependency in entry.get('add_dependencies',[]):
    if dependency not in bykey[k]['dependencyKeys']:
     bykey[k]['dependencyKeys'].append(dependency);manifest_changed=True
   if staged:staged_files[k]=Path(staged)
   r['counts']['icon_repairs']+=entry.get('icon_repairs',0);r['counts']['icons_checked']+=entry.get('icons_checked',0)
   r['counts']['ads_controllers']+=entry.get('ads_controllers',0);r['counts']['animation_remaps']+=ar;r['counts']['animation_normalized']+=an;r['counts']['animation_unresolved']+=au
   r['counts']['processed']+=1;r['counts']['effect_refs']+=entry.get('effect_count',0);r['counts']['optic_repairs']+=entry.get('optic_count',0);r['counts']['shader_refs']+=ns;r['counts']['audio_clips']+=na
   if staged or (not apply and (ns or na or ar or an or entry.get("ads_controllers",0) or entry.get("icon_repairs",0) or entry.get("effect_count",0) or entry.get("optic_count",0))):r['counts']['changed_bundles']+=1
   if any('REVIEW' in n or 'unresolved' in n or 'unknown old' in n or 'no unique' in n for n in notes):r['counts']['review_entries']+=1
   r['bundles'].append(entry)
   if ns or na or ar or an or entry.get("ads_controllers",0) or entry.get('icon_repairs',0) or entry.get('effect_count',0) or entry.get('optic_count',0) or status=='skipped safely' or index%50==0:log(f'[{index}/{len(jobs)}] {k}: {status} | shaders {ns}, sound clips {na}, animation references {ar}, ADS controllers {entry.get("ads_controllers",0)}, unresolved {au}, icons {ic}'+(' (cached)' if hit else ''))
   if index%100==0:save()
  # Resolve a missing texture dependency only through unique, exact CAB/PID
  # ownership observed in this pack. This leaves original texture bytes intact.
  from bundle_guard import recover_dependencies
  recovered=recover_dependencies(entries,r["bundles"]) if only is None else []
  if recovered:
   manifest_changed=True
   for consumer,owner in recovered:log(f"Verified missing texture dependency: {consumer} -> {owner}")
  r["counts"]["texture_dependencies_added"]=len(recovered)
  r["counts"].update(review_counts(r["bundles"]))
  # V17 live trace proves WithAnimatorAiming=False alone does not resolve the native EVOLYS gate.
  # Audit the candidate templates without extending an unverified workaround to more weapons.
  ads_changes,ads_notes,ads_count=[],[],0
  if do_animation and only!=set() and any(x.get("ads_dormant") for x in r["bundles"]):
   pending,notes,_=ads_template.plan(root,r["bundles"])
   ads_notes=[("REVIEW ADS TEMPLATE (candidate only; not applied)"+n[len("ADS TEMPLATE"):]) if n.startswith("ADS TEMPLATE") else n for n in notes]
   if pending:ads_notes.append("REVIEW ADS: V17 native procedural flag alone did not resolve the live failure; no additional template flags changed.")
  r["counts"]["ads_templates"]=ads_count
  r["counts"]["ads_template_files_changed"]=len(ads_changes)
  r["global_notes"].extend(ads_notes)
  for n in ads_notes:log(n)
  if progress:progress(len(jobs),len(jobs),'Finalizing report')
  r['counts']['manifest_changed']=int(manifest_changed)
  if apply:
   if staged_files or dllchanges or quest_changes or ads_changes or category_changes or manifest_changed or force_copy:
    size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    if shutil.disk_usage(runfolder).free<size+100_000_000:raise ValueError('Not enough free disk space for the verified mod copy.')
    log(f'Preparing {size/1e9:.2f} GB mod copy only after changes were identified.')
    shutil.copytree(root,copy)
    for key,staged in staged_files.items():
     # The worker writes only to the isolated overlay. Verify output before moving it.
     record=next(x for x in r['bundles'] if x['key']==key)
     if sha(staged.read_bytes())!=record['converted_sha256']:raise ValueError('Staged bundle changed: '+key)
     os.replace(staged,copy/'bundles'/key)
    for name,b in dllchanges.items():write_atomic(copy/name,b)
    if quest_changes:
     qm.apply(copy,quest_changes);r['counts']['quest_files_changed']=len(quest_changes)
     log(f'Migrated {len(quest_changes)} custom quest JSON files in the output copy.')
    if ads_changes:
     ads_template.apply(copy,ads_changes)
     log(f"Set native procedural ADS mode on {ads_count} verified custom item template(s).")
    if category_changes:
     category_migration.apply(copy,category_changes)
     log(f"Migrated {category_count} legacy machine-gun item categories using local stock clone parents.")
    if manifest_changed:write_atomic(copy/'bundles.json',(json.dumps(original,indent=2)+'\n').encode())
    if overlay.exists():shutil.rmtree(overlay)
   else:
    copy=None;r['output']=None
    log('No supported changes; skipped full mod copy and installation.')
  if use_cache:
   try:save_cache(use_cache,root,context,new_cache)
   except Exception as e:log('Scan cache could not be saved; future runs will re-scan: '+str(e))
  log(f"Verified cached bundles: {r['counts']['cache_hits']}/{len(jobs)}")
  warnings=(r['counts']['review_entries'] or any('REVIEW' in n for n in r['global_notes']) or any(x['status']=='not changed' or any('REVIEW' in n for n in x['notes']) for x in r['dlls']))
  r['status']='COMPLETED — MANUAL REVIEW REQUIRED' if warnings else 'COMPLETED — STATIC VALIDATION ONLY'
  log(r['status'])
 except Exception as ex:
  r['status']='FAILED — DO NOT INSTALL';r['global_notes'].append('ERROR '+str(ex));log(r['status']+': '+str(ex))
 finally:save()
 log('Report: '+str(runfolder/'REPORT.txt'))
 if copy:log('Output copy: '+str(copy))
 return r,runfolder
def gui():
 from launcher_ui import main
 main()
def main():
 p=argparse.ArgumentParser(description='Local SPT 5.0 WTT asset compatibility helper; originals preserved.')
 p.add_argument('--server-only',action='store_true');p.add_argument('--quests-only',action='store_true');p.add_argument('--mod');p.add_argument('--shaders');p.add_argument('--commonlib');p.add_argument('--server-dir');p.add_argument('--out');p.add_argument('--apply',action='store_true');p.add_argument('--no-shaders',action='store_true');p.add_argument('--no-audio',action='store_true');p.add_argument('--keep-guid',action='store_true')
 p.add_argument('--animations-only',action='store_true');p.add_argument('--conflicts-only',action='store_true');p.add_argument('--animation-filter',default='');p.add_argument('--legacy-assets');p.add_argument('--no-animations',action='store_true')
 args=p.parse_args()
 if args.mod:
  if not args.out:p.error('--out is required for CLI use')
  if args.apply and args.server_only:p.error('--apply and --server-only cannot be combined')
  if args.animations_only:
   r,_=run_animations(args.mod,args.shaders,args.out,apply=args.apply,filter_text=args.animation_filter,legacy_root=args.legacy_assets);return 1 if r['status'].startswith('FAILED') else 0
  if args.conflicts_only:
   if args.apply:p.error('Conflict scan is read-only')
   r,_=run_conflicts(args.mod,args.out);return 0
  if args.quests_only:
   if args.server_only:p.error('--quests-only and --server-only cannot be combined')
   r,_=run_quest_only(args.mod,args.out,apply=args.apply)
   return 1 if r['status'].startswith('FAILED') else 0
  r,_=run(args.mod,args.shaders,args.commonlib,args.out,apply=args.apply,local_identity=not args.keep_guid,do_shader=not args.no_shaders,do_audio=not args.no_audio,serverdir=args.server_dir,only=set() if args.server_only else None,do_animation=not args.no_animations,legacy_root=args.legacy_assets)
  return 1 if r['status'].startswith('FAILED') else 0
 gui();return 0
if __name__=='__main__':raise SystemExit(main())
