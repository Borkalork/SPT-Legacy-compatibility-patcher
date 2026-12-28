"""Resolve exact Unity CAB/PID references through a mod's declared dependency graph."""
from __future__ import annotations
from collections import defaultdict
from binary import Asset,Bundle,i32,q64
from audio_port import parse
from shaders import shader_catalog
from bundle_guard import TEXTURE_TYPES

def units(path):
    z=Bundle(path.read_bytes())
    for cab,raw in z.files():
        if not cab.endswith(('.resource','.resS')):
            yield cab,Asset(raw)

def closure(key,graph):
    seen=set();stack=list(graph.get(key,()))
    while stack:
        k=stack.pop()
        if k==key or k in seen or k not in graph:continue
        seen.add(k);stack.extend(graph[k])
    return seen

def mono_roles(a,scripts):
    own=a.scripts()
    for o in a.objects:
        if o.cls!=114:continue
        f=a.reader(o);f.seek(16);fid=i32(f);pid=q64(f)
        name=own.get(pid) if fid==0 else scripts.get(a.externals[fid-1].rsplit('/',1)[-1],{}).get(pid) if 0<fid<=len(a.externals) else None
        if name:yield o.pid,name

def owner_for(fid,pid,cab,key,externals,allowed,local_banks):
    if not pid:return None
    if fid==0:return (key,cab,pid) if pid in local_banks else None
    if not 0<fid<=len(externals):return None
    ext=externals[fid-1].rsplit('/',1)[-1]
    owner=allowed.get(ext)
    if not owner or pid not in owner['banks']:return None
    return owner['key'],ext,pid

def graph_scan(entries,files,shared,log,audio=True):
    edges={e['key']:e['dependencyKeys'] for e in entries};deps={k:closure(k,edges) for k in edges}
    ownerkeys=sorted(set().union(*deps.values()) if deps else set())
    indexed={};notes=[];fps=[];good=True
    def review(msg):
        nonlocal good
        good=False;notes.append('REVIEW '+msg)
    # Index only actually referenced custom dependencies; no pack-size preload.
    for key in ownerkeys:
        path=files[key];fps+=shared.fingerprint([path])
        if not path.is_file():review('missing custom dependency '+key);continue
        try:
            per={}
            for cab,a in units(path):
                per[cab]={'key':key,'scripts':a.scripts(),'clips':{o.pid:a.name(o) for o in a.objects if o.cls==74},
                          'objects':{o.pid:o.cls for o in a.objects if o.cls in (1,4,91,95,221)}, 'banks':set(), 'mono':[(o.pid,a.body(o)[16:28]) for o in a.objects if o.cls==114],
                          'externals':a.externals,'textures':{o.pid for o in a.objects if o.cls in TEXTURE_TYPES},'has_shaders':bool(a.shaders()),'shader_catalog':{}}
            if any(v['has_shaders'] for v in per.values()):
                try:
                    cats=shader_catalog(path.read_bytes())
                    for cab,v in per.items():v['shader_catalog']=cats.get('archive:/'+cab+'/'+cab,{})
                except Exception as e:review('custom dependency shader index '+key+': '+str(e))
            indexed[key]=per
        except Exception as e:review('custom dependency index '+key+': '+str(e))
    def allowed_for(key):
        candidates=defaultdict(list)
        for dep in deps[key]:
            for cab,value in indexed.get(dep,{}).items():candidates[cab].append(value)
        return {cab:values[0] for cab,values in candidates.items() if len(values)==1}
    def scripts_for(key):
        return {cab:{pid:n for pid,n in val['scripts'].items() if n in ('WeaponSoundPlayer','SoundBank','PreviewPivot','WeaponPrefab','TransformLinks','MuzzleManager','MuzzleSmoke','OpticSight','ScopeData','ScopeEffectsData','ScopeCameraData','OpticSettings')} for cab,val in allowed_for(key).items() if any(n in ('WeaponSoundPlayer','SoundBank','PreviewPivot','WeaponPrefab','TransformLinks','MuzzleManager','MuzzleSmoke','OpticSight','ScopeData','ScopeEffectsData','ScopeCameraData','OpticSettings') for n in val['scripts'].values())}
    # Resolve bank MonoScript IDs, including a script stored in another declared CAB.
    import struct
    for key,per in indexed.items():
        external=scripts_for(key)
        for cab,val in per.items():
            for pid,raw in val.pop('mono'):
                if len(raw)!=12:continue
                fid,sid=struct.unpack('<iq',raw)
                ext=val['externals']
                name=val['scripts'].get(sid) if fid==0 else external.get(ext[fid-1].rsplit('/',1)[-1],{}).get(sid) if 0<fid<=len(ext) else None
                if name=='SoundBank':val['banks'].add(pid)
    config={}
    requests=defaultdict(set);delegations=defaultdict(set);blocks=defaultdict(set)
    for key in edges:
        allowed=allowed_for(key)
        if allowed:
            config[key]={'textures':{c:v['textures'] for c,v in allowed.items()},'clips':{c:v['clips'] for c,v in allowed.items()},'objects':{c:v['objects'] for c,v in allowed.items()},'scripts':scripts_for(key),'shader_catalog':{'archive:/'+c+'/'+c:v['shader_catalog'] for c,v in allowed.items() if v['shader_catalog']}}
        if not audio or not any(v['banks'] or 'WeaponSoundPlayer' in v['scripts'].values() for v in allowed.values()):continue
        path=files[key]
        if not path.is_file():continue
        # Include consumer digests: a changed player mapping invalidates cached bank checks.
        fps+=shared.fingerprint([path])
        try:
            for cab,a in units(path):
                scripts=scripts_for(key)
                if not a.tree or not any(name=='WeaponSoundPlayer' for _,name in mono_roles(a,scripts)):continue
                _,banks,players=parse(a,scripts)
                for _,refs,nonauto in players:
                    for i in (0,3):
                        fid,pid=refs[i];tfid,tpid=refs[i+1]
                        if not pid or not (fid or tfid):continue
                        body=owner_for(fid,pid,cab,key,a.externals,allowed,banks)
                        tail=owner_for(tfid,tpid,cab,key,a.externals,allowed,banks)
                        if body and ((tail and body[:2]==tail[:2]) or not tpid):
                            requests[body[:2]].add((body[2],tail[2] if tail else 0))
                            delegations[(key,cab)].add((fid,pid,tfid,tpid))
                        else:
                            if body:blocks[body[:2]].add(body[2])
                            notes.append(f'REVIEW external audio pair in {key}: body {pid} / tail {tpid} not in the same verified owner; no conversion guessed.')
        except Exception as e:review('dependency-linked audio scan '+key+': '+str(e))
    for (key,cab),pairs in requests.items():config.setdefault(key,{}).setdefault('pairs',{})[cab]=sorted(pairs)
    for (key,cab),pairs in delegations.items():config.setdefault(key,{}).setdefault('delegated',{})[cab]=sorted(pairs)
    for (key,cab),pids in blocks.items():config.setdefault(key,{}).setdefault('blocked',{})[cab]=sorted(pids)
    notes.insert(0,f'Custom dependency graph: {len(indexed)} dependency bundle(s), {sum(len(x) for x in requests.values())} exact external firing-bank pair(s), {sum(len(v["clips"]) for per in indexed.values() for v in per.values())} indexed animation clips.')
    for note in notes:log(note)
    return config,fps,notes,good
