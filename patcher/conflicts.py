"""Read-only duplicate custom-item definition scanner."""
import datetime,json,re,hashlib
from pathlib import Path
import quest_migration as qm
from jsonc_reader import loads as load_jsonc
HEX=re.compile(r'^[a-fA-F0-9]{24}$')
def definition(d):
 return isinstance(d,dict) and (('itemTplToClone' in d and 'overrideProperties' in d) or ('_props' in d and '_parent' in d) or ('overrideProperties' in d and ('parentId' in d or 'cloneItemId' in d)))
def ids(d):
 if isinstance(d,list):
  for v in d:yield from ids(v)
 elif isinstance(d,dict):
  if definition(d):
   for key in ('_id','id','itemId','newItemId','tpl'):
    v=d.get(key)
    if isinstance(v,str) and HEX.fullmatch(v):yield v.lower();break
  for k,v in d.items():
   if HEX.fullmatch(k) and definition(v):yield k.lower()
   elif k in ('items','Items','CustomItems','customItems','data') and isinstance(v,(list,dict)):yield from ids(v)
def run_conflicts(mod,outparent,log=print):
 root=Path(mod).resolve();out=Path(outparent).resolve()
 mods=next((p for p in [root,*root.parents] if p.name.lower()=='mods'),None)
 if mods is None:raise ValueError('Select an installed mod inside SPT_Runtime/user/mods, or the mods folder itself')
 if out==mods or mods in out.parents:raise ValueError('Choose output outside the live mods directory')
 folder=out/('MOD-CONFLICTS-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'));folder.mkdir(parents=True)
 owners={};unknown=[];files=0;bundle_owners={};bundle_errors=[]
 for m in sorted(mods.iterdir()):
  if not m.is_dir() or m.is_symlink() or getattr(m,'is_junction',lambda:False)():continue
  manifest=m/'bundles.json'
  if manifest.is_file() and not manifest.is_symlink():
   try:
    for entry in json.loads(manifest.read_text(encoding='utf-8-sig')).get('manifest',[]):
     key=entry.get('key')
     if not isinstance(key,str) or not key or '\\' in key or '..' in Path(key).parts or Path(key).is_absolute():continue
     f=m/'bundles'/key
     if not f.resolve().is_relative_to((m/'bundles').resolve()) or f.is_symlink() or getattr(f,'is_junction',lambda:False)():continue
     bundle_owners.setdefault(key.casefold(),[]).append((m.name,key,f))
   except Exception as e:bundle_errors.append(f'{m.name}: {e}')
  for rel in ('db/CustomItems','content/items'):
   d=m/rel
   if not d.is_dir():continue
   for p in sorted(q for q in d.rglob('*') if q.is_file() and q.suffix.lower() in ('.json','.jsonc')):
    if p.is_symlink() or not p.resolve().is_relative_to(m.resolve()):continue
    files+=1
    try:
     text=p.read_text(encoding='utf-8-sig')
     found=set(ids(load_jsonc(text) if p.suffix.lower()=='.jsonc' else json.loads(text)))
     if not found:unknown.append(str(p.relative_to(mods)))
     for i in found:owners.setdefault(i,[]).append((m.name,str(p.relative_to(mods))))
    except Exception as ex:unknown.append(str(p.relative_to(mods))+': '+str(ex))
 duplicates={i:vs for i,vs in owners.items() if len({x[0] for x in vs})>1}
 bundle_duplicates={}
 for key,entries in bundle_owners.items():
  if len({m for m,_,_ in entries})<2:continue
  values=[]
  for m,k,p in entries:
   try:
    with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
   except OSError:sha=None
   values.append({'mod':m,'key':k,'sha256':sha})
  bundle_duplicates[key]={'owners':values,'different_or_missing':any(not v['sha256'] for v in values) or len({v['sha256'] for v in values})>1}
 r={'status':'COMPLETED — REVIEW DUPLICATES' if duplicates or bundle_duplicates else 'COMPLETED — NO DUPLICATES IN RECOGNIZED DEFINITIONS','counts':{'files':files,'unique_ids':len(owners),'duplicate_ids':len(duplicates),'unrecognized_files':len(unknown),'duplicate_bundle_keys':len(bundle_duplicates),'conflicting_bundle_keys':sum(v['different_or_missing'] for v in bundle_duplicates.values())},'duplicates':duplicates,'unknown':unknown,'bundle_duplicates':bundle_duplicates,'bundle_errors':bundle_errors}
 lines=['SPT 5.0 WTT V30 CONFLICT SCAN',str(mods),r['status'],str(r['counts']),'Read-only. Recognized custom-item JSON and JSONC definitions only; other schemas, DLL-defined items and quest conflicts may not be detected. No mod was disabled.','']
 for i,vs in duplicates.items():lines+=[i,*('  '+p for _,p in vs)]
 lines+=['','DUPLICATE BUNDLE KEYS (case-insensitive; diagnostic only):']
 for key,info in bundle_duplicates.items():
  lines.append(key+' — '+('DIFFERENT/MISSING FILES' if info['different_or_missing'] else 'same bytes'))
  lines.extend('  '+row['mod']+' / '+row['key']+' SHA256 '+str(row['sha256']) for row in info['owners'])
 lines+=bundle_errors+['','Unrecognized files:']+unknown
 qm.atomic_bytes(folder/'REPORT.txt',('\n'.join(lines)+'\n').encode());qm.atomic_bytes(folder/'REPORT.json',json.dumps(r,indent=2).encode())
 log(r['status']);log(str(r['counts']));log('Report: '+str(folder/'REPORT.txt'));return r,folder
