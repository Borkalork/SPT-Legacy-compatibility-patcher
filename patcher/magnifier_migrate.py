"""Migrate verified two-mode legacy scope/magnifier assemblies against a local stock HHS-1.
Never copy stock assets into the patcher or mutate the original material objects.
Only exact legacy graph layouts with separate front/rear lens renderers qualify.
"""
from __future__ import annotations
import io
import re
import struct
from pathlib import Path
from binary import Asset, Bundle, astr, sstr, i32, u32, q64
from optic_migrate import (BASE_FIELDS, CAMERA_MAP, EFFECT_MAP, fields, get, put,
    field_pointer, tree_for, verified_role, role_ref, local, go_components,
    go_name, pp, script_body, align_metadata, bundle_body)
from bundle_guard import validate as validate_materials
from shaders import Shaders, patch as shader_patch

HHS='assets/content/items/mods/scopes/scope_all_eotech_hhs_1.bundle'
ROLE_SET={'ScopeData','ScopeCameraData','ScopeEffectsData','OpticSight','CollimatorSight','ScopePrefabCache'}
STOCK_SET={'OpticSettings','OpticSight','CollimatorSight','ScopePrefabCache'}
SLOT=('m_Materials','#49','0')
LENS_NAME=re.compile(r'^(FrontLens|RearLens)(?:\.\d+)?$',re.I)

def components(a):
    out={}
    for o in a.objects:
        if o.cls!=114:continue
        r=verified_role(a,o)
        if r and r[0] in ROLE_SET | STOCK_SET:
            if r[0] in out:raise ValueError('multiple '+r[0]+' components')
            out[r[0]]=(o,r[1],r)
    return out

def manifest_info(a):
    matches=[o for o in a.objects if o.cls==142]
    if len(matches)!=1:raise ValueError('expected a single AssetBundle manifest')
    o=matches[0];f=a.reader(o);name=astr(f);count=u32(f)
    if count>100000:raise ValueError('oversized preload array')
    ptrs=[(i32(f),q64(f)) for _ in range(count)]
    if u32(f)!=1:raise ValueError('expected one prefab container')
    asset=astr(f);start,length=i32(f),i32(f);root=(i32(f),q64(f))
    if (start,length)!=(0,count) or local(a,root,{1}) is None:raise ValueError('unexpected preload range')
    if (i32(f),i32(f),i32(f),q64(f))!=(0,0,0,0):raise ValueError('unexpected main asset')
    return o, name, root, ptrs

def lookup(a,o):
    d=a.body(o)
    return d,fields(tree_for(a,o),d)

def object_go(a,o):
    d,s=lookup(a,o)
    return local(a,field_pointer(d,s,'#374'),{1})

def renderer_slot(a,o):
    d,s=lookup(a,o)
    if get(d,s,'m_Materials')[:4]!=struct.pack('<I',1):
        raise ValueError('lens renderer does not have exactly one material')
    return d,s,field_pointer(d,s,*SLOT)

def transform(a,go):
    ps,_=go_components(a,go)
    ts=[local(a,p,{4}) for p in ps if p[0]==0 and p[1] in a.byid and a.byid[p[1]].cls==4]
    if len(ts)!=1:raise ValueError('unverified GameObject transform')
    return ts[0]

def mode_ancestor(a,go):
    t=transform(a,go);seen=set()
    while t.pid not in seen:
        seen.add(t.pid);g=object_go(a,t);name=go_name(a,g)
        if name in ('mode_000','mode_001'):return name,g.pid
        d,s=lookup(a,t);parent=field_pointer(d,s,'m_Father')
        if parent==(0,0):return None
        t=local(a,parent,{4})
    raise ValueError('transform hierarchy cycle')

def stock_catalog(root):
    p=Path(root)/HHS
    if not p.is_file():raise ValueError('local stock HHS-1 bundle missing: '+str(p))
    z=Bundle(p.read_bytes())
    if not z.revision.startswith('6000.'):raise ValueError('stock HHS-1 is not Unity 6')
    for cab,b in z.files():
        if cab.endswith(('.resource','.resS')):continue
        a=Asset(b)
        if a.version!=23 or not a.tree:continue
        found=components(a)
        if set(found)!=STOCK_SET:continue
        refs={k:role_ref(a,v[0]) for k,v in found.items()}
        sr=refs['OpticSettings'];d,s=sr['data'],sr['spans']
        for k in [('_camera','_isAdjustableOptic'),('_nightVision','_isEnabled'),('_thermalVision','_isEnabled')]:
            if get(d,s,*k)!=bytes(4):raise ValueError('stock HHS-1 is not a discrete daytime optic')
        for key in s:
            if key and key[-1]=='m_FileID' and key[0] not in BASE_FIELDS:
                if field_pointer(d,s,*key[:-1])!=(0,0):raise ValueError('stock settings contain a non-null asset reference')
        if get(d,s,'_aimModule')!=bytes(40):raise ValueError('stock aim module not empty')
        sight=refs['OpticSight'];decor=local(a,field_pointer(sight['data'],sight['spans'],'DecorLensRenderer'),{23})
        # Stock renderer type tree may be stripped. Verify the exact single
        # local material reference using the unique native optic lens shader.
        candidates=[]
        for m,n,_,ref in a.mat_ptrs():
            if ref[0] or ref[1] not in a.byid:continue
            sh=a.byid[ref[1]]
            if sh.cls!=48 or sstr('CW FX/OpticLens') not in a.body(sh):continue
            if all(sstr(x) in a.body(m) for x in ('_EnvTex','_MainColor','_FresnelColor','_FresnelPower','_SwitchToSight')) and a.body(decor).count(pp(m.pid))==1:
                candidates.append(m)
        if len(candidates)!=1:raise ValueError('unique stock G33 decorative lens material not verified')
        mat=candidates[0]
        _,name,_,preloads=manifest_info(a)
        if name.lower()!=HHS or (0,mat.pid) not in preloads:raise ValueError('stock HHS-1 bundle metadata mismatch')
        return {'roles':refs,'material':mat.pid,'cab':f'archive:/{cab}/{cab}','dependency':HHS}
    raise ValueError('no verified HHS-1 component graph')

def append_material_preload(a,ab,removed,material,cab):
    # Original single-root preload list must cover every original dependency.
    before,_,_,_=manifest_info(a)
    if before.pid!=ab.pid:raise ValueError('manifest identity mismatch')
    data=bundle_body(a,ab,{(0,p) for p in removed},None,None,cab.rsplit('/',1)[-1].lower())
    f=io.BytesIO(data);astr(f);off=f.tell();n=u32(f)
    ptrs=[(i32(f),q64(f)) for _ in range(n)];end=f.tell()
    if material in ptrs:raise ValueError('unexpected existing stock material preload')
    if u32(f)!=1:raise ValueError('unexpected container count')
    astr(f);span=f.tell()
    if (i32(f),i32(f))!=(0,n):raise ValueError('unexpected updated preload range')
    result=bytearray(data);struct.pack_into('<I',result,off,n+1)
    struct.pack_into('<i',result,span+4,n+1)
    result[end:end]=pp(material[1],material[0])
    return bytes(result)

def migrate_asset(a,stock,notes):
    if a.version not in (21,22) or not a.tree:return a.b,0
    roles=components(a)
    if set(roles)!=ROLE_SET:return a.b,0
    ref=stock['roles']
    obs={k:v[0] for k,v in roles.items()}
    # Validate the exact two-mode cache and local relationships, not file names.
    sight,coll,cache=obs['OpticSight'],obs['CollimatorSight'],obs['ScopePrefabCache']
    s,ss=lookup(a,sight);c,cs=lookup(a,coll);ca,cas=lookup(a,cache)
    mode0=mode_ancestor(a,object_go(a,sight));mode1=mode_ancestor(a,object_go(a,coll))
    if not mode0 or not mode1 or mode0[0]!='mode_000' or mode1[0]!='mode_001':raise ValueError('not a matching two-mode scope')
    if get(ca,cas,'_scopeModeInfos')[:4]!=struct.pack('<I',2):raise ValueError('scope cache is not a two-mode layout')
    for i,branch,optic,col in (('0',mode0,sight.pid,0),('1',mode1,0,coll.pid)):
        prefix=('_scopeModeInfos','#49',i)
        expected={'ModeGameObject':(0,branch[1]),'OpticSight':(0,optic),'CollimatorSight':(0,col)}
        if any(field_pointer(ca,cas,*prefix,k)!=v for k,v in expected.items()):raise ValueError('scope mode cache references do not match the two verified modes')
    if tuple(tree_for(a,cache))!=tuple(ref['ScopePrefabCache']['tree']):raise ValueError('scope cache schema differs')
    ab,_,root,_=manifest_info(a)
    if object_go(a,cache).pid!=root[1]:raise ValueError('scope cache is not on prefab root')
    settings,cam,fx=obs['ScopeData'],obs['ScopeCameraData'],obs['ScopeEffectsData']
    d,ds=lookup(a,settings);v,vs=lookup(a,cam);e,es=lookup(a,fx)
    if field_pointer(s,ss,'ScopeData')!=(0,settings.pid) or field_pointer(d,ds,'PostEffectsData')!=(0,fx.pid):raise ValueError('scope graph links mismatch')
    for name in ('Reticle','NightVisionData','ThermalVisionData'):
        if field_pointer(d,ds,name)!=(0,0):raise ValueError('special optic unsupported')
    go=object_go(a,settings);ps,off=go_components(a,go)
    if mode_ancestor(a,go)!=mode0 or object_go(a,cam).pid!=go.pid or object_go(a,fx).pid!=go.pid or any((0,o.pid) not in ps for o in (settings,cam,fx)):raise ValueError('scope camera/effects ownership mismatch')
    if any(get(e,es,k)[0] for k in ('FastVignette','Fisheye','UltimateBloom')):raise ValueError('unsupported enabled scope effect')
    fov,near,far=(struct.unpack('<f',get(v,vs,k))[0] for k in ('FieldOfView','NearClipPlane','FarClipPlane'))
    if not 0.05<=fov<=150 or not 0.00001<=near<far<=100000:raise ValueError('invalid camera values')
    lens=local(a,field_pointer(s,ss,'LensRenderer'),{23})
    if mode_ancestor(a,object_go(a,lens))!=mode0:raise ValueError('magnified reticle not on mode 0')
    local(a,field_pointer(s,ss,'ScopeTransform'),{4})
    _,_,mark=renderer_slot(a,lens);mk=local(a,mark,{21})
    material_refs={o.pid:(name,ptr) for o,name,_,ptr in a.mat_ptrs()}
    if material_refs[mk.pid][1][1] not in (8707602837007464315,5186746345875867476):raise ValueError('magnified reticle shader role not verified')
    collrenderer=local(a,field_pointer(c,cs,'CollimatorMeshRenderer'),{23})
    if object_go(a,collrenderer).pid!=object_go(a,coll).pid or renderer_slot(a,collrenderer)[2]!=field_pointer(c,cs,'CollimatorMaterial'):raise ValueError('legacy collimator renderer binding differs')
    # The nine supplied combos encode each decorative lens using the SAME
    # opaque material as the magnifier body. Do not change that shared material.
    # Rebind only the four physical lens renderers to the local stock G33 lens.
    lenses={};body_objects=[]
    for o in a.objects:
        if o.cls!=23:continue
        g=object_go(a,o);name=go_name(a,g)
        m=LENS_NAME.fullmatch(name)
        if not m and not name.lower().startswith('body_low'):continue
        branch=mode_ancestor(a,g)
        if branch not in (mode0,mode1):continue
        data,sp,ptr=renderer_slot(a,o)
        if m:
            key=(branch[0],m.group(1).lower())
            if key in lenses:raise ValueError('ambiguous physical lens renderer')
            lenses[key]=(o,data,sp,ptr)
        else:body_objects.append((branch[0],ptr))
    if set(lenses)!={(m,n) for m in ('mode_000','mode_001') for n in ('frontlens','rearlens')}:raise ValueError('four distinct magnifier lens renderers not found')
    originals={x[3] for x in lenses.values()}
    if len(originals)!=1:raise ValueError('lens materials are not the known shared body layout')
    original=next(iter(originals));body=local(a,original,{21})
    if material_refs[body.pid][1][1] not in (6014991791773097075,-7759032465914335435) or not all((m,original) in body_objects for m in ('mode_000','mode_001')):raise ValueError('opaque magnifier body sharing not verified')
    if stock['cab'] in a.externals:raise ValueError('unexpected prior stock lens dependency')
    material=(len(a.externals)+1,stock['material'])
    edits={};type_changes={};converted=set()
    def rewrite_component(old,role,body):
        refdata=ref[role]
        script=roles[old][1];obj=obs[old]
        if script.pid in edits:raise ValueError('shared optic script record')
        edits[obj.pid]=bytes(body);edits[script.pid]=script_body(a,script,refdata)
        type_changes[obj.typeindex]=refdata;converted.add(obj.pid)
    def base_copy(old_d,old_sp,new):
        target=bytearray(ref[new]['data']);sp=ref[new]['spans']
        for key in BASE_FIELDS:put(target,sp,(key,),get(old_d,old_sp,key))
        return target,sp
    target,sp=base_copy(d,ds,'OpticSettings')
    for old,new in CAMERA_MAP.items():put(target,sp,new,get(v,vs,old))
    for old,new in EFFECT_MAP.items():put(target,sp,('_postEffects',)+new,get(e,es,old))
    rewrite_component('ScopeData','OpticSettings',target)
    target,sp=base_copy(s,ss,'OpticSight')
    for k in ('LensRenderer','ScopeTransform','DistanceToCamera','IsThermalSightAvailableAt45Degrees'):put(target,sp,(k,),get(s,ss,k))
    put(target,sp,('_opticSettings',),pp(settings.pid))
    put(target,sp,('DecorLensRenderer',),pp(lenses[('mode_000','rearlens')][0].pid))
    rewrite_component('OpticSight','OpticSight',target)
    target,sp=base_copy(c,cs,'CollimatorSight')
    rewrite_component('CollimatorSight','CollimatorSight',target)
    rewrite_component('ScopePrefabCache','ScopePrefabCache',ca)
    for o,data,sp,_ in lenses.values():
        target=bytearray(data);put(target,sp,SLOT,pp(material[1],material[0]));edits[o.pid]=bytes(target)
    deleted={cam.pid,fx.pid}
    retained=[p for p in ps if p not in {(0,p) for p in deleted}]
    edits[go.pid]=struct.pack('<I',len(retained))+b''.join(pp(p,f) for f,p in retained)+a.body(go)[off:]
    edits[ab.pid]=append_material_preload(a,ab,deleted,material,stock['cab'])
    for ti in type_changes:
        if any(o.pid not in converted for o in a.objects if o.typeindex==ti):raise ValueError('shared optic type record')
    for obj in a.objects:
        if obj.pid not in deleted and any(pp(pid) in edits.get(obj.pid,a.body(obj)) for pid in deleted):raise ValueError('unhandled reference to obsolete optic component')
    staged=Asset(a.rebuild(edits,stock['cab']))
    result=align_metadata(staged,type_changes,deleted);check=Asset(result)
    if set(check.byid)!=set(a.byid)-deleted or check.externals!=staged.externals:raise ValueError('bad migrated object table')
    for o in check.objects:
        if check.body(o)!=edits.get(o.pid,a.body(a.byid[o.pid])):raise ValueError('unexpected migrated object change')
        if o.typeindex in type_changes and check.trees[o.typeindex]!=type_changes[o.typeindex]['tree']:raise ValueError('migrated schema mismatch')
    for pid in converted:
        o=check.byid[pid];r=verified_role(check,o);rr=type_changes[o.typeindex]
        if r is None or r[2]!=rr['identity'] or r[4]!=rr['property_hash']:raise ValueError('migrated script identity mismatch')
        fields(check.trees[o.typeindex],check.body(o))
    _,_,_,preloads=manifest_info(check)
    if material not in preloads:raise ValueError('missing stock lens preload')
    notes.append(f'MAGNIFIER GRAPH VERIFIED: {fov:g}° original camera, both mode links, scope and collimator migrated; four lens slots rebound to local stock G33 glass, original body materials untouched.')
    return result,1

def patch_combo_shaders(a,blob,engine,edits,notes):
    """Use existing V34 shader rules plus the verified red-dot glass role
    inside a proven magnifier combo (not an indiscriminate lens substitution)."""
    nshader,newexternal=shader_patch(a,blob,engine,edits,notes)
    from optic_materials import schema_for,GLASS,LEGACY_LENS_ID,BASE_IDS
    from shaders import update_ab
    ptrmap={};fixed=[]
    for o,name,off,ptr in a.mat_ptrs():
        if ptr[1]==LEGACY_LENS_ID and ptr[0] and a.externals[ptr[0]-1]==engine.path and schema_for(a,o,engine)==GLASS:
            dest=(ptr[0],BASE_IDS[GLASS]);body=bytearray(a.body(o));struct.pack_into('<iq',body,off,*dest)
            edits[o.pid]=bytes(body);ptrmap[ptr]=dest;fixed.append(name)
    if ptrmap:
        if any(ptr in ptrmap and o.pid not in edits for o,_,_,ptr in a.mat_ptrs()):raise ValueError('shared legacy glass shader not fully verified')
        update_ab(a,edits,ptrmap,None)
        for name in fixed:
            notes[:]=[m for m in notes if m!=f'REVIEW {name}: unknown old base-game shader ID {LEGACY_LENS_ID}']
            notes.append(f'OPTIC SCHEMA VERIFIED {name}: old red-dot glass -> {GLASS}')
    return nshader+len(fixed),newexternal

def migrate_bundle(blob,stock,engine,notes):
    z=Bundle(blob)
    if not z.revision.startswith(('2019.4.','2022.3.')):return blob,0
    changes={};count=0
    for cab,b in z.files():
        if cab.endswith(('.resource','.resS')):continue
        a=Asset(b)
        try:new,n=migrate_asset(a,stock,notes)
        except (ValueError,KeyError,IndexError,TypeError,struct.error) as ex:
            # Only flag candidates actually resembling a two-mode magnifier.
            if all(sstr(x) in b for x in ('ScopeData','ScopeCameraData','ScopeEffectsData','FrontLens','RearLens')):
                notes.append('REVIEW magnifier graph: '+str(ex))
            continue
        if not n:continue
        a=Asset(new);edits={}
        nshader,newexternal=patch_combo_shaders(a,blob,engine,edits,notes)
        if edits:new=a.rebuild(edits,newexternal)
        changes[cab]=new;count+=n
    if not changes:return blob,0
    converted=z.rebuild(changes)
    validate_materials(blob,converted,{'shader':engine})
    return converted,count

def epic_asset_path(relative):
    """Manifest-declared bundles only; no filename or folder category assumptions."""
    rel=Path(relative);parts=tuple(p.casefold() for p in rel.parts)
    return (not rel.is_absolute() and '..' not in rel.parts and
            not any(':' in p or chr(92) in p for p in rel.parts) and
            (parts==('bundles.json',) or (len(parts)>=2 and parts[0]=='bundles' and rel.suffix.casefold()=='.bundle')))

def plan_epic(root,shaderfile,notes,preview_rows=None):
    """Classify every declared bundle by its actual component graph."""
    from quest_migration import Change, checked_path, load_json, json_bytes
    from fixed_scope_migrate import catalog as fixed_catalog, migrate_bundle as migrate_fixed
    from universal_optics import inspect, simple_bundle
    root=Path(root);manifest=checked_path(root,Path('bundles.json'))
    if not manifest.is_file():
        notes.append('REVIEW optic repair: Epic bundles.json not available; no optic changes.');return [],0
    if not shaderfile or not Path(shaderfile).is_file():
        notes.append('REVIEW optic repair: local stock shader library unavailable; no optic changes.');return [],0
    original=manifest.read_bytes();doc=load_json(original);entries=doc.get('manifest') if isinstance(doc,dict) else None
    if not isinstance(entries,list) or not entries:raise ValueError('unrecognized Epic manifest layout')
    entries_by_key={}
    for entry in entries:
        k=entry['key'];deps=entry['dependencyKeys']
        if not isinstance(k,str) or not k or chr(92) in k or ':' in k or Path(k).is_absolute() or '..' in Path(k).parts or not isinstance(deps,list) or any(not isinstance(d,str) for d in deps):
            raise ValueError('invalid bundle manifest entry')
        if k.casefold() in entries_by_key:raise ValueError('duplicate bundle manifest key')
        entries_by_key[k.casefold()]=entry
    candidates=[(e,Path('bundles')/e['key']) for e in entries if epic_asset_path(Path('bundles')/e['key'])]
    if not candidates:return [],0
    shaderfile=Path(shaderfile);base_index=shaderfile.parent/'Windows.json'
    base=load_json(base_index.read_bytes()) if base_index.is_file() else None
    if 'shaders' in entries_by_key or (base is not None and 'shaders' not in base):raise ValueError('verified stock shaders dependency unavailable')
    catalogs={};attempted=set()
    def get_stock(kind):
        if kind in attempted:return catalogs.get(kind)
        attempted.add(kind)
        try:
            stock=stock_catalog(shaderfile.parent) if kind=='magnifiers' else fixed_catalog(shaderfile.parent)
            dep=stock['dependency']
            if dep.casefold() in entries_by_key:raise ValueError('stock optic dependency is overridden by the mod')
            if base is not None and dep not in base:raise ValueError('stock optic dependency not present in game manifest')
            catalogs[kind]=stock;return stock
        except Exception as ex:
            notes.append(f'REVIEW {kind} stage unavailable: {ex}');return None
    engine=Shaders(shaderfile,[],notes.append)
    pending=[];count=0;classified=0
    for entry,rel in candidates:
        p=checked_path(root,rel)
        if not p.is_file():
            notes.append('REVIEW bundle missing: '+entry['key']);continue
        before=p.read_bytes();messages=[]
        try:
            kinds,targets=inspect(before,preview_rows is not None)
            if targets and preview_rows is not None:preview_rows.append({'key':entry['key'],'status':'unchanged','preview_targets':targets})
            if not kinds:continue
            classified+=1;after=before;n=0;deps=[]
            if len(kinds)>1:raise ValueError('mixed independent optic graph families; original retained')
            kind=next(iter(kinds))
            if kind=='magnifiers':
                stock=get_stock('magnifiers')
                if stock:after,n=migrate_bundle(before,stock,engine,messages)
                if n:deps=[stock['dependency'],'shaders']
            elif kind=='scopes':
                stock=get_stock('scopes')
                if stock:after,n=migrate_fixed(before,stock,engine,messages)
                if n:deps=[stock['dependency'],'shaders']
            else:
                stock=get_stock('magnifiers') if kind=='collimator' else None
                after,n=simple_bundle(before,stock,engine,messages,kind)
                if n:deps=['shaders']
            if not n and kind in ('magnifiers','scopes') and before.startswith(b'UnityFS\0'):
                if kind=='scopes' and 'scopes' in catalogs or kind=='magnifiers' and 'magnifiers' in catalogs:
                    after,n=simple_bundle(before,None,engine,messages,'legacy')
                    if n:deps=['shaders'];messages.append('REVIEW legacy component graph retained; only independently verified shader references repaired.')
            if n:
                if after==before:raise ValueError('no changed data for migrated optic')
                for dep in deps:
                    if dep not in entry['dependencyKeys']:entry['dependencyKeys'].append(dep)
                pending.append(Change(rel,before,after,[]));count+=1
            elif kind in ('magnifiers','scopes'):
                messages.append('REVIEW recognized legacy optic graph not fully migrated; original retained.')
        except Exception as ex:messages.append('REVIEW optic inspection/migration failed; original retained: '+str(ex))
        notes.extend(entry['key']+' | '+m for m in messages)
    notes.append(f'Content-based optic scan: {len(candidates)} declared bundles, {classified} optical graphs, {count} bundle repairs.')
    if pending:
        new=json_bytes(doc,original)
        if new!=original:pending.append(Change(Path('bundles.json'),original,new,[]))
    return pending,count
