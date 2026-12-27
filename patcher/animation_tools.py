"""Repair proven stale animation clip references; preserve local animation data."""
from __future__ import annotations
import collections,copy,datetime,hashlib,json,math,os,struct
from pathlib import Path
from binary import Asset,Bundle
import quest_migration as qm

SHARED = {
 'assets/content/weapons/weapon_root_anim_fix.bundle':'CAB-8a68447ea041f0b58561cec492246d9e',
 'assets/content/weapons/additional_hands/client_assets.bundle':'CAB-b2f2d5fadcc105de0af445e424050483',
}
# These aliases are narrow, explicit state-to-clip names. Ambiguous states are not guessed.
ALIASES={'hand_faceshield_on':'fshield_on','hand_faceshield_off':'fshield_off',
         'hand_nv_on 0':'hand_nv_on','Trunk Open':'hand_cover_open','Trunk Close':'hand_cover_close'}
# OPEN_* states refer to the separate directional rotary-door interaction set.
# Only use the rot_ variant when the exact ordinary and rotary names both
# exist in the current target; conflicting multi-state refs stay unresolved.
ROTARY={'OPEN_PUSH_LEFT_HINGE':'rot_push_hinge_left','OPEN_PUSH_RIGHT_HINGE':'rot_push_hinge_right',
        'OPEN_PULL_LEFT_HINGE':'rot_pull_hinge_left','OPEN_PULL_RIGHT_HINGE':'rot_pull_hinge_right'}
ROOT='weapon_root_anim_fix'
EXACT={'hand_drop_stuff','hand_nv_off','hand_nv_on','hand_key_use','hand_slap_forward',
       'generic_0','generic_90','generic_180','generic_270','push_hinge_left','push_hinge_right','pull_hinge_right','pull_hinge_left',ROOT}
GESTURES=['gestures_00_there','gestures_01_hold','gestures_02_friendly','gestures_03_get_off','gestures_04_ok','gestures_05_no','gestures_06_come_with_me']
def sha(b):return hashlib.sha256(b).hexdigest()
def game_root(path):
 if not path:return None
 p=Path(path).resolve()
 return p.parent if p.is_file() else p
def target_catalog(root,legacy=False):
 root=game_root(root);out={};notes=[]
 if not root:return out,['REVIEW Select the game shaders file or Windows StreamingAssets folder for animation repair.']
 for rel,cab in SHARED.items():
  p=root/rel
  if not p.is_file():notes.append('REVIEW animation dependency not found: '+str(p));continue
  try:
   z=Bundle(p.read_bytes())
   if not legacy and not z.revision.startswith('6000.'):raise ValueError('not a Unity 6 game bundle')
   a=next(Asset(b) for n,b in z.files() if n==cab)
   d={o.pid:a.name(o) for o in a.objects if o.cls==74}
   if not d:raise ValueError('no AnimationClip objects')
   out[cab]=d;notes.append(f'Animation dependency {rel}: {len(d)} clips, Unity {z.revision}')
  except Exception as ex:notes.append('REVIEW '+rel+': '+str(ex))
 return out,notes
def stock_state_catalog(root,target):
 """Use local stock controllers as semantic evidence, never copy their clips."""
 import UnityPy
 root=game_root(root)
 if not root:return {},[]
 paths=[root/'assets/content/weapons/animations'/n for n in ('spirit_animations.bundle','simple_animations.bundle')]
 evidence=collections.defaultdict(set);notes=[]
 for p in paths:
  if not p.is_file():continue
  try:
   if p.stat().st_size>256*1024*1024:
    notes.append('Stock controller evidence skipped (large file): '+p.name);continue
   blob=p.read_bytes();z=Bundle(blob)
   if not z.revision.startswith('6000.'):raise ValueError('not Unity 6')
   env=UnityPy.load(blob);groups=collections.defaultdict(dict)
   for o in env.objects:groups[o.assets_file.name][o.path_id]=o
   for n,raw in z.files():
    if n.endswith(('.resource','.resS')):continue
    a=Asset(raw);readers=groups.get(n,{})
    if not readers and len(groups)==1:readers=next(iter(groups.values()))
    for o in a.objects:
     if o.cls!=91 or o.pid not in readers:continue
     try:d=readers[o.pid].read_typetree();states,_=clip_evidence(d)
     except Exception:continue
     for ref,ss in states.items():
      fid,pid=ref
      if not 0<fid<=len(a.externals):continue
      cab=a.externals[fid-1].rsplit('/',1)[-1]
      if pid not in target.get(cab,{}):continue
      for state in ss:evidence[(cab,state)].add(target[cab][pid])
   del env,z,blob
  except Exception as ex:notes.append('REVIEW stock controller evidence '+p.name+': '+str(ex))
 notes.append(f'Stock controller evidence: {len(evidence)} named external-clip states (ambiguous matches remain unchanged).')
 return dict(evidence),notes
def clip_evidence(controller):
 """Collect state-level semantic names and exact ordinal gesture blend evidence."""
 names=collections.defaultdict(set);gestures=collections.defaultdict(set);tos=dict(controller['m_TOS'])
 clips=controller['m_AnimationClips']
 for machine in controller['m_Controller']['m_StateMachineArray']:
  for wrap in machine['data']['m_StateConstantArray']:
   s=wrap['data'];name=tos.get(s['m_FullPathID'],tos.get(s['m_NameID'],'')).rsplit('.',1)[-1]
   for tree in s['m_BlendTreeConstantArray']:
    nodes=[n['data'] for n in tree['data']['m_NodeArray']]
    for n in nodes:
     idx=n['m_ClipID']
     if 0<=idx<len(clips):names[(clips[idx]['m_FileID'],clips[idx]['m_PathID'])].add(name)
    if name=='GESTURES' and nodes:
     root=nodes[0];thresholds=root['m_Blend1dData']['data']['m_ChildThresholdArray'];children=root['m_ChildIndices']
     if thresholds==list(range(7)) and len(children)==7 and all(0<=i<len(nodes) for i in children):
      for j,i in enumerate(children):
       idx=nodes[i]['m_ClipID']
       if 0<=idx<len(clips):gestures[(clips[idx]['m_FileID'],clips[idx]['m_PathID'])].add(GESTURES[j])
 return names,gestures
def ptr(d):return d['m_FileID'],d['m_PathID']
def resolve(a,p,states,gesture,target,legacy,stock=None,custom=None):
 fid,pid=p
 if not pid:return None,'null clip'
 if fid==0:
  return None,('local clip' if pid in a.byid and a.byid[pid].cls==74 else 'REVIEW missing or wrong-type local clip')
 if fid<0 or fid>len(a.externals):return None,'REVIEW invalid external file index'
 cab=a.externals[fid-1].rsplit('/',1)[-1]
 if cab in (custom or {}):
  return None,('already valid custom clip' if pid in custom[cab] else 'REVIEW missing custom animation clip in '+cab)
 if cab not in target:return None,'REVIEW dependency not indexed: '+cab
 clips=target[cab]
 if pid in clips:return None,'already valid'
 oldname=legacy.get(cab,{}).get(pid)
 candidate=oldname
 stockmatch=False
 if not candidate and states and stock and 'GESTURES' not in states:
  candidates=[stock.get((cab,state),set()) for state in states]
  if all(len(c)==1 for c in candidates) and len(set.union(*[set(c) for c in candidates]))==1:
   candidate=next(iter(candidates[0]));stockmatch=True
 if not candidate and len(states)==1:
  state=next(iter(states))
  if state in EXACT:candidate=state
  elif state in ALIASES:candidate=ALIASES[state]
  elif state in ROTARY and ROTARY[state] in clips.values() and ROTARY[state][4:] in clips.values():candidate=ROTARY[state]
  elif state=='GESTURES' and len(gesture)==1:candidate=next(iter(gesture))
 if not candidate:return None,'REVIEW old ID missing; ambiguous states: '+', '.join(sorted(states))
 matches=[i for i,name in clips.items() if name==candidate]
 if len(matches)!=1:return None,'REVIEW no unique current clip named '+candidate
 return (fid,matches[0]),f'{candidate} ({"old clip name" if oldname else "matching stock controller state" if stockmatch else "matching controller state / gesture ordinal"})'
def rig_check(a,readers,info,external_objects,external_scripts):
 """Check typed weapon rig links and normalize cached transform quaternions only."""
 from audio_port import script_name
 from binary import i32,q64
 edits={};scripts=a.scripts()
 def check(ref,types,label):
  if not isinstance(ref,dict):return
  fid,pid=ptr(ref)
  if not pid:return
  if fid==0:cls=a.byid[pid].cls if pid in a.byid else None
  elif 0<fid<=len(a.externals):
   cab=a.externals[fid-1].rsplit('/',1)[-1]
   if cab not in external_objects:return
   cls=external_objects[cab].get(pid)
  else:cls=None
  if cls not in types:
   info['unresolved']+=1;info['notes'].append(f'REVIEW rig {label}: missing/wrong-type reference {fid}:{pid}; ADS/animation may fail')
 for o in a.objects:
  if o.cls!=114 or o.pid not in readers:continue
  f=a.reader(o);f.seek(16);fid=i32(f);sid=q64(f)
  name=scripts.get(sid) if fid==0 else script_name(a,fid,sid,external_scripts)
  if name not in ('WeaponPrefab','TransformLinks'):continue
  try:
   reader=readers[o.pid];d=reader.read_typetree()
   if name=='WeaponPrefab':
    for field,types in (('_weaponObject',{1}),('_originalAnimatorController',{91,221}),('_localWeaponRoot',{4}),('_animatorSimple',{95}),('_animatorSpirit',{95})):
     check(d.get(field),types,field)
    depth=d.get('DefaultAimPlane',{}).get('Depth')
    if isinstance(depth,(int,float)) and not math.isfinite(depth):
     info['unresolved']+=1;info['notes'].append('REVIEW rig nonfinite DefaultAimPlane.Depth; actual ADS plane geometry required')
   else:
    for ref in d.get('Transforms',[]):check(ref,{4},'TransformLinks.Transforms')
    check(d.get('Self'),{4},'TransformLinks.Self')
    changed=0
    for cached in d.get('_cachedTransforms',[]):
     check(cached.get('Transform'),{4},'cached Transform')
     q=cached.get('Rotation',{})
     if not all(k in q for k in 'xyzw'):continue
     values=[q[k] for k in 'xyzw'];norm=math.sqrt(sum(v*v for v in values))
     if not math.isfinite(norm) or norm<.25 or norm>4:
      info['unresolved']+=1;info['notes'].append('REVIEW rig invalid cached rotation; no angle guessed')
     elif abs(norm-1)>.01:
      for k,v in zip('xyzw',values):q[k]=v/norm
      changed+=1
    if changed:
     old=reader.read_typetree()
     if reader.save_typetree(old)!=a.body(o):raise ValueError('rig no-op serialization not byte-identical')
     new=reader.save_typetree(d)
     if len(new)!=o.size:raise ValueError('rig object size changed')
     edits[o.pid]=new;info['normalized']+=changed;info['notes'].append(f'Normalize {changed} cached rig rotations without changing angles')
  except Exception as e:
   info['unresolved']+=1;info['notes'].append('REVIEW rig check '+name+': '+str(e))
 return edits

def patch_bundle(blob,target,legacy=None,scan=False,stock=None,parsed=None,custom=None,normalize=True,external_objects=None,external_scripts=None):
 import UnityPy
 legacy=legacy or {};z=parsed if parsed is not None else Bundle(blob)
 info={'engine':z.revision,'controllers':0,'local_clips':0,'external_unique':0,'remapped':0,'normalized':0,'unresolved':0,'notes':[]}
 if not z.revision.startswith(('2019.4.','2022.3.')):
  info['notes'].append('REVIEW unsupported animation bundle engine '+z.revision);return blob,info
 env=UnityPy.load(blob);groups=collections.defaultdict(dict)
 for o in env.objects:groups[o.assets_file.name][o.path_id]=o
 changes={}
 for name,raw in z.files():
  if name.endswith(('.resource','.resS')):continue
  a=Asset(raw)
  if a.version not in (21,22):continue
  readers=groups.get(name,{})
  if not readers and len(groups)==1:readers=next(iter(groups.values()))
  edits=rig_check(a,readers,info,external_objects or {},external_scripts or {}) if normalize else {};remaps={};controller_edits={}
  for o in a.objects:
   if o.cls==4 and normalize:
    reader=readers.get(o.pid)
    if not reader:continue
    try:
     d=reader.read_typetree();q=tuple(d['m_LocalRotation'][k] for k in 'xyzw');norm=math.sqrt(sum(v*v for v in q))
     if not math.isfinite(norm) or norm<.25 or norm>4:
      info['notes'].append(f'REVIEW invalid Transform rotation {o.pid}; orientation cannot be inferred');info['unresolved']+=1
     elif abs(norm-1)>.01:
      b=a.body(o)
      if struct.unpack_from('<4f',b,12)!=q:raise ValueError('unknown rotation field layout')
      edits[o.pid]=b[:12]+struct.pack('<4f',*(v/norm for v in q))+b[28:]
      info['normalized']+=1;info['notes'].append(f'Normalize Transform {o.pid} without changing angle')
    except Exception as ex:info['notes'].append('REVIEW Transform read: '+str(ex))
   if o.cls!=91:continue
   info['controllers']+=1
   reader=readers.get(o.pid)
   if not reader:raise ValueError('AnimationController reader missing')
   d=reader.read_typetree()
   if reader.save_typetree(d)!=a.body(o):raise ValueError('controller no-op serialization not byte-identical')
   states,gestures=clip_evidence(d);unique={ptr(x) for x in d['m_AnimationClips']}
   info['local_clips']+=sum(1 for f,p in unique if f==0 and p)
   info['external_unique']+=sum(1 for f,p in unique if f!=0 and p)
   mapping={}
   for p in sorted(unique):
    dest,note=resolve(a,p,states[p],gestures[p],target,legacy,stock,custom)
    if dest:
     mapping[p]=dest;info['notes'].append(f'Animation {p[1]} -> {dest[1]}: {note}')
    elif note.startswith('REVIEW'):
     info['unresolved']+=1;info['notes'].append(f'{note} ({p[0]}:{p[1]})')
   if mapping:
    for p,dest in mapping.items():
     if p in remaps and remaps[p]!=dest:raise ValueError('conflicting animation remaps')
     remaps[p]=dest
    for p in d['m_AnimationClips']:
     if ptr(p) in mapping:p['m_FileID'],p['m_PathID']=mapping[ptr(p)]
    controller_edits[o.pid]=reader.save_typetree(d)
    if len(controller_edits[o.pid])!=o.size:raise ValueError('controller size unexpectedly changed')
  if remaps:
   obs=[o for o in a.objects if o.cls==142]
   if len(obs)!=1:raise ValueError('expected one bundle preload table')
   ab=obs[0];reader=readers[ab.pid];d=reader.read_typetree()
   if reader.save_typetree(d)!=a.body(ab):raise ValueError('preload table no-op not byte-identical')
   hits=collections.Counter()
   for p in d['m_PreloadTable']:
    old=ptr(p)
    if old in remaps:p['m_FileID'],p['m_PathID']=remaps[old];hits[old]+=1
   # The clip must have had a typed preload reference; otherwise do not publish an incomplete patch.
   if set(hits)!=set(remaps):raise ValueError('some old clips lack preload refs; no animation edits written')
   b=reader.save_typetree(d)
   if len(b)!=ab.size:raise ValueError('preload table size changed')
   edits.update(controller_edits);edits[ab.pid]=b;info['remapped']+=len(remaps)
  if edits and not scan:changes[name]=a.rebuild(edits)
 return (z.rebuild(changes) if changes else blob),info

def run_animations(mod,shader,outparent,apply=False,filter_text='',legacy_root=None,log=print):
 from patcher import read_manifest,inside,reject_links
 root=Path(mod).resolve();out=Path(outparent).resolve()
 if not root.is_dir():raise ValueError('Select a mod folder containing bundles.json')
 if inside(out,root) or any(p.name.lower()=='mods' for p in [out,*out.parents]):raise ValueError('Output must be outside the selected mod and live mods directory')
 from epic_compat import is_epic
 if is_epic(root):raise ValueError("Epic's AIO uses protected original assets; use its server compatibility profile.")
 reject_links(root)
 _,_,files=read_manifest(root)
 terms=[x.strip().lower() for x in filter_text.replace(';',',').split(',') if x.strip()]
 selected={k:p for k,p in files.items() if 'container' in Path(k).name.lower() and (not terms or any(t in k.lower() for t in terms))}
 if not selected:raise ValueError('No matching weapon container bundles; check animation filter')
 folder=out/(root.name+'-ANIMATIONS-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'));folder.mkdir(parents=True)
 target,notes=target_catalog(shader);stock,snotes=stock_state_catalog(shader,target);notes+=snotes;legacy={}
 if legacy_root:
  legacy,lnotes=target_catalog(legacy_root,legacy=True);notes+=['Original '+n for n in lnotes]
 r={'status':'INCOMPLETE','input':str(root),'mode':'REPAIR (BACKUP)' if apply else 'SCAN','counts':{'bundles':len(selected),'changed_bundles':0,'remapped':0,'normalized':0,'unresolved':0},'notes':notes,'bundles':[]}
 def save():
  qm.atomic_bytes(folder/'REPORT.json',json.dumps(r,indent=2).encode())
  lines=['SPT 5.0 WTT V4 ANIMATION REPORT',r['mode'],r['status'],str(root),str(r['counts']),*r['notes'],'','Animation references only; no local clips, sounds, or shaders replaced. Static validation does not guarantee in-game behavior.']
  if apply:lines+=['Backups: '+str(folder/'animation-backup'),'Restore corresponding bundle files with Tarkov and SPT closed.']
  for b in r['bundles']:lines+=['',b['key']+' '+b['status'],*('  '+n for n in b['notes'])]
  qm.atomic_bytes(folder/'REPORT.txt',('\n'.join(lines)+'\n').encode())
 for n in notes:log(n)
 for i,(k,p) in enumerate(selected.items(),1):
  try:
   orig=p.read_bytes();result,info=patch_bundle(orig,target,legacy,scan=not apply,stock=stock)
   changed=info['remapped']+info['normalized']
   info['status']='repair available' if changed else 'no supported changes'
   if apply and result!=orig:
    backup=folder/'animation-backup'/'bundles'/k
    backup.parent.mkdir(parents=True,exist_ok=True);qm.atomic_bytes(backup,orig)
    if backup.read_bytes()!=orig or p.read_bytes()!=orig:raise ValueError('backup or source verification failed')
    qm.atomic_bytes(p,result)
    if p.read_bytes()!=result:qm.atomic_bytes(p,orig);raise ValueError('write verification failed; original restored')
    info['status']='repaired; backup saved';r['counts']['changed_bundles']+=1
    info.update(original_sha256=sha(orig),converted_sha256=sha(result))
   for field in ('remapped','normalized','unresolved'):r['counts'][field]+=info[field]
  except Exception as ex:
   info={'status':'skipped safely','notes':['REVIEW '+str(ex)]};r['counts']['unresolved']+=1
  info['key']=k;r['bundles'].append(info);log(f'[{i}/{len(selected)}] {k}: {info["status"]}; remaps {info.get("remapped",0)}, unresolved {info.get("unresolved",0)}')
  save()
 r['status']='COMPLETED — REVIEW REMAINING ANIMATION REFERENCES' if r['counts']['unresolved'] or any('REVIEW' in n for n in notes) else 'COMPLETED — STATIC VALIDATION ONLY'
 save();log(r['status']);log('Report: '+str(folder/'REPORT.txt'));return r,folder
