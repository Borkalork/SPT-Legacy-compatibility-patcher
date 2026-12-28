"""Content-driven optic classifier and isolated collimator migration.

No filename, product name, or optics category is used as repair authority.
An unknown or special scope is reported rather than given a guessed camera.
"""
from binary import Asset, Bundle, sstr
from optic_migrate import (BASE_FIELDS, OLD_ROLES, fields, get, put, field_pointer,
    tree_for, verified_role, script_body, align_metadata, local)
from optic_materials import schema_for,COLLIMATOR,GLASS,LEGACY_LENS_ID,BASE_IDS
from bundle_guard import validate
from shaders import patch as shader_patch, update_ab

def inspect(blob,preview=False):
    z=Bundle(blob)
    kinds=set();targets=[]
    if not z.revision.startswith(('2019.4.','2022.3.','6000.')):return kinds,targets
    from runtime_targets import collect
    for cab,b in z.files():
        if cab.endswith(('.resource','.resS')):continue
        # Decompressed serialized strings are only a prefilter; actual script
        # identity and typed fields are always checked before changes.
        maybe=any(sstr(r) in b for r in ('ScopeData','OpticSight','CollimatorSight','OpticSettings'))
        gun=preview and sstr('WeaponPrefab') in b
        if not (maybe or gun):continue
        a=Asset(b)
        if gun:
            try:targets.extend(collect(a))
            except (ValueError,KeyError,IndexError,TypeError):pass
        if not maybe or a.version not in (21,22) or not a.tree:continue
        roles={r[0] for o in a.objects if o.cls==114 for r in [verified_role(a,o)] if r}
        if 'ScopeData' in roles:
            if 'CollimatorSight' in roles:
                kinds.add('magnifiers')
            else:kinds.add('scopes')
        elif 'CollimatorSight' in roles and not roles.intersection({'ScopeData','OpticSettings','OpticSight'}):
            kinds.add('collimator')
        elif roles.intersection({'OpticSight','OpticSettings'}):
            # Already-current graph may still contain known stale shader PPtrs.
            kinds.add('current')
    return kinds,targets

def collimator_asset(a,stock,engine,notes):
    """V35's verified two-field legacy collimator -> current base component.
    Original mark and renderer binding must already exist and agree."""
    from magnifier_migrate import lookup,object_go,renderer_slot
    roles=[(o,r) for o in a.objects if o.cls==114 for r in [verified_role(a,o)] if r and r[0]=='CollimatorSight']
    if not roles:return a.b,0
    if any(r and r[0] in ('ScopeData','OpticSight','OpticSettings') for o in a.objects if o.cls==114 for r in [verified_role(a,o)]):return a.b,0
    edits={};types={};converted=set()
    if not stock:return a.b,0
    ref=stock['roles']['CollimatorSight']
    for o,r in roles:
        body,sp=lookup(a,o)
        if tuple(tree_for(a,o))==tuple(ref['tree']):continue
        if r[2]!=('CollimatorSight','CollimatorSight','','Assembly-CSharp') or r[4].hex()!='fdcbe22dc783ffa93a7308767cd9d521':raise ValueError('unknown legacy collimator identity')
        renderer=local(a,field_pointer(body,sp,'CollimatorMeshRenderer'),{23})
        if object_go(a,renderer).pid!=object_go(a,o).pid:raise ValueError('collimator renderer owner mismatch')
        ptr=field_pointer(body,sp,'CollimatorMaterial')
        if renderer_slot(a,renderer)[2]!=ptr:raise ValueError('collimator material binding differs')
        # The renderer itself is unchanged, including an external material.
        # Require local typed mark evidence or exact previously verified
        # external binding retained on the renderer.
        if ptr[0]==0:
            material=local(a,ptr,{21})
            if schema_for(a,material,engine)!=COLLIMATOR:raise ValueError('local collimator mark not verified')
        elif not 0<ptr[0]<=len(a.externals) or not ptr[1]:raise ValueError('invalid original external mark')
        new=bytearray(ref['data'])
        for key in BASE_FIELDS:put(new,ref['spans'],(key,),get(body,sp,key))
        edits[o.pid]=bytes(new);edits[r[1].pid]=script_body(a,r[1],ref)
        types[o.typeindex]=ref;converted.add(o.pid)
    if not converted:return a.b,0
    for ti in types:
        if any(x.pid not in converted for x in a.objects if x.typeindex==ti):raise ValueError('shared collimator type')
    staged=Asset(a.rebuild(edits));result=align_metadata(staged,types,set());check=Asset(result)
    if set(check.byid)!=set(a.byid) or check.externals!=a.externals:raise ValueError('collimator object set changed')
    for x in check.objects:
        if check.body(x)!=edits.get(x.pid,a.body(a.byid[x.pid])):raise ValueError('collimator unexpected body change')
    for pid in converted:
        x=check.byid[pid];r=verified_role(check,x)
        if r[2]!=ref['identity'] or r[4]!=ref['property_hash'] or tree_for(check,x)!=ref['tree']:raise ValueError('collimator identity mismatch')
    notes.append(f'COLLIMATOR VERIFIED: {len(converted)} component(s), original mark and renderer preserved.')
    return result,len(converted)

def shader_only(a,blob,engine,notes,collimator=False):
    """Known exact shader remaps; never apply red-dot glass to a magnified scope."""
    from magnifier_migrate import patch_combo_shaders
    edits={}
    n,ext=(patch_combo_shaders if collimator else shader_patch)(a,blob,engine,edits,notes)
    return (a.rebuild(edits,ext),n) if edits else (a.b,0)

def simple_bundle(blob,stock,engine,notes,kind):
    z=Bundle(blob);changes={}
    for cab,b in z.files():
        if cab.endswith(('.resource','.resS')):continue
        a=Asset(b)
        if not a.tree or a.version not in (21,22):continue
        roles={r[0] for o in a.objects if o.cls==114 for r in [verified_role(a,o)] if r}
        if kind=='collimator' and ('CollimatorSight' not in roles or roles.intersection({'ScopeData','OpticSight','OpticSettings'})):continue
        if kind=='current' and not roles.intersection({'OpticSight','OpticSettings'}):continue
        if kind=='legacy' and 'ScopeData' not in roles:continue
        if kind=='collimator':
            try:b2,_=collimator_asset(a,stock,engine,notes)
            except (ValueError,KeyError,IndexError,TypeError) as ex:
                notes.append('REVIEW collimator graph: '+str(ex));b2=b
        else:b2=b
        after,_=shader_only(Asset(b2),blob,engine,notes,kind=='collimator')
        if after!=b:changes[cab]=after
    if not changes:return blob,0
    result=z.rebuild(changes);validate(blob,result,{'shader':engine});return result,1
