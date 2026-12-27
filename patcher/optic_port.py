"""Stock-verified optic MonoScript identity repair; never invent optic layouts."""
from pathlib import Path
from binary import Asset, Bundle, sstr, i32, q64
from preview_schema import decode_stock_tree, script_metadata, script_reference

SCOPE_PATHS=tuple('assets/content/items/mods/scopes/'+p+'.bundle' for p in (
 'scope_base_progress_pu_3,5x','scope_base_trijicon_acog_ta01nsn_4x32',
 'scope_aug_steyr_stg77_optic_1,5x','scope_30mm_eotech_vudu_1_6x24',
 'scope_all_elcan_specter_dr_1-4'))
ROLES={'ScopeData','ScopeEffectsData','ScopeCameraData','ScopePrefabCache',
       'OpticSight','OpticSettings','ScopeReticle','ScopeThermalVisionData',
       'ScopeNightVisionData'}

def catalog(root):
    refs={};notes=[]
    if root:
        for rel in SCOPE_PATHS:
            p=Path(root)/rel
            if not p.is_file():continue
            try:
                bundle=Bundle(p.read_bytes())
                if not bundle.revision.startswith('6000.'):continue
                for cab,b in bundle.files():
                    if cab.endswith(('.resource','.resS')):continue
                    a=Asset(b)
                    if a.version!=23 or not a.tree:continue
                    for o in a.objects:
                        if o.cls!=114:continue
                        script=script_reference(a,o)
                        if script is None:continue
                        identity,_,prop=script_metadata(a,script)
                        name=identity[1]
                        if name not in ROLES:continue
                        hp,_,_,th,raw=a.type_records[o.typeindex]
                        tree,_=decode_stock_tree(raw)
                        value=(identity,prop,tuple(tree),a.b[hp-16:hp],th)
                        if value not in refs.setdefault(name,[]):refs[name].append(value)
                notes.append('Stock optic reference checked: '+p.name)
            except Exception as e:notes.append('REVIEW stock optic reference '+p.name+': '+str(e))
    notes.append('Verified stock optic classes: '+', '.join(sorted(refs)) if refs else
                 'REVIEW no supported current stock optic schema found; missing optic component layouts cannot be inferred.')
    return refs,notes

def patch(a,refs,notes,external_scripts=None,scan=False):
    if not a.tree or a.version not in (21,22):return a.b,0
    consumers={};external=set()
    for o in a.objects:
        if o.cls!=114:continue
        script=script_reference(a,o)
        if script:
            if a.name(script) in ROLES:consumers.setdefault(script.pid,[]).append(o)
        else:
            f=a.reader(o);f.seek(16);fid,pid=i32(f),q64(f)
            if 0<fid<=len(a.externals):
                role=(external_scripts or {}).get(a.externals[fid-1].rsplit('/',1)[-1],{}).get(pid)
                if role in ROLES:external.add(role)
    for role in sorted(external):
        notes.append('REVIEW external optic script '+role+': schema not changed from consumer; owner must be verified.')
    scripts={};typefix={};expected={}
    for pid,obs in consumers.items():
        script=a.byid[pid]
        try:
            ident,off,prop=script_metadata(a,script);role=ident[1]
            if role not in ROLES:continue
            variants=[r for r in refs.get(role,[]) if all(tuple(a.trees[o.typeindex])==r[2] for o in obs)]
            if not variants:
                notes.append('REVIEW optic '+role+': no exact current same-class schema; original component preserved.')
                continue
            if len(variants)!=1:
                notes.append('REVIEW optic '+role+': ambiguous current stock script definitions; original preserved.')
                continue
            new,hashval,tree,sid,th=variants[0]
            if new[:2]!=ident[:2]:continue
            # Local MonoScript identity only. Do not change a shared type
            # record if its consumers cannot all be verified as this script.
            tis={o.typeindex for o in obs}
            if any(x.cls==114 and x.typeindex in tis and script_reference(a,x)!=script for x in a.objects):
                notes.append('REVIEW optic '+role+': shared type with different script owner; preserved.');continue
            b=a.body(script)
            nb=b[:off]+hashval+b''.join(sstr(x) for x in new[1:])
            changes={}
            for ti in tis:
                hp=a.type_records[ti][0];newhash=sid+th
                if a.b[hp-16:hp+16]!=newhash:changes[ti]=newhash
            if b==nb and not changes:continue
            scripts[pid]=nb;typefix.update(changes);expected[pid]=(new,hashval)
            notes.append('Optic '+role+': exact stock schema verified; updated local script/type metadata, all component values preserved.')
        except Exception as e:notes.append('REVIEW optic metadata: '+str(e))
    if scan or not scripts:return a.b,len(scripts)
    rebuilt=Asset(a.rebuild(scripts))
    raw=bytearray(rebuilt.b)
    for ti,val in typefix.items():
        hp=rebuilt.type_records[ti][0];raw[hp-16:hp+16]=val
    result=bytes(raw);check=Asset(result)
    if check.externals!=a.externals or check.trees!=a.trees or len(check.objects)!=len(a.objects):
        raise ValueError('optic metadata round-trip failed')
    for o,x in zip(a.objects,check.objects):
        if (o.pid,o.cls,o.typeindex)!=(x.pid,x.cls,x.typeindex) or check.body(x)!=scripts.get(o.pid,a.body(o)):
            raise ValueError('optic component body changed unexpectedly')
    for pid,(identity,prop) in expected.items():
        i,_,h=script_metadata(check,check.byid[pid])
        if (i,h)!=(identity,prop):raise ValueError('optic metadata verification failed')
    return result,len(scripts)
