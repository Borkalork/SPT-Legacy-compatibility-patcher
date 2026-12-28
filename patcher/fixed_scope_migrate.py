"""Verified legacy discrete optics; original mesh/reticle/material data retained.

Called for declared Epic AIO scope bundles. Uses local current-game schema and
shader only, not shipped assets. Unrecognized graphs are left unchanged.
"""
from binary import Asset, Bundle, sstr
from optic_migrate import ACOG, ELCAN, OLD_ROLES, gather_stock, migrate, verified_role
from bundle_guard import validate
from shaders import patch as shader_patch

def catalog(root):
    # An actual current-game ACOG is the closest fixed-power prototype.
    # ELCAN is an independently verified discrete-optic schema fallback.
    for dep in (ACOG, ELCAN):
        stock=gather_stock(root,dep)
        if stock:return stock
    raise ValueError("no verified local current-game ACOG or ELCAN optic schema")

def migrate_bundle(blob,stock,engine,notes):
    z=Bundle(blob)
    if not z.revision.startswith(('2019.4.','2022.3.')):return blob,0
    changes={}
    for cab,b in z.files():
        if cab.endswith(('.resource','.resS')):continue
        a=Asset(b)
        if a.version not in (21,22) or not a.tree:continue
        from collections import Counter
        roles=Counter(r[0] for o in a.objects if o.cls==114
                      for r in [verified_role(a,o)] if r and r[0] in OLD_ROLES)
        if not roles.get('ScopeData'):continue # already ported or not a scope
        if not roles.get('ScopeData') or any(roles[r]!=roles['ScopeData'] for r in OLD_ROLES):
            notes.append("REVIEW fixed scope: not a verified complete legacy graph; retained.")
            continue
        new,n,dep=migrate(a,stock,notes)
        if not n:continue
        if n!=2*roles['ScopeData']+1 or dep!=stock['dependency']:raise ValueError("unexpected fixed scope migration result")
        # Correct old known reticle/back-lens/body shader IDs, too. The new
        # exact local optic lens pointer is already validated by migrate().
        a=Asset(new);edits={};shader_notes=[]
        _,ext=shader_patch(a,blob,engine,edits,shader_notes)
        for msg in shader_notes:
            if 'unresolved external shader ID' in msg and stock['shader'][0] in msg and str(stock['shader'][1]) in msg:
                continue # verified above; not an unresolved custom shader
            notes.append(msg)
        if edits:new=a.rebuild(edits,ext)
        changes[cab]=new
    if not changes:return blob,0
    if len(changes)!=1:raise ValueError("unexpected multiple fixed optical asset files")
    converted=z.rebuild(changes)
    validate(blob,converted,{'shader':engine,'optic_refs':{'__discrete_migration__':stock}})
    return converted,1
