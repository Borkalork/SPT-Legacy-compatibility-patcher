"""Migrate only proven stock-equivalent preview component schemas.

The Unity 6 stock weapon has a new empty Renderers vector and a null
overrideIcon sprite reference. This ports their schema and default
serialization together; it does not alter visible geometry, camera angles,
the weapon object references or the animation controller. Unknown layouts
are never rewritten.
"""
from __future__ import annotations
import struct
from pathlib import Path
from binary import Asset,Bundle,i32,q64,astr,pad
from icon_port import role_objects,STOCK_PATHS

NAMES=('WeaponPrefab','PreviewPivot')

def script_metadata(a,script):
    f=a.reader(script);name=astr(f);i32(f);off=f.tell();prop=f.read(16)
    identity=(name,astr(f),astr(f),astr(f))
    if f.tell()!=script.size or len(prop)!=16:raise ValueError('unexpected MonoScript metadata layout')
    return identity,off,prop
def script_reference(a,o):
    f=a.reader(o);f.seek(16);fid,pid=i32(f),q64(f)
    if fid or pid not in a.byid or a.byid[pid].cls!=115:return None
    return a.byid[pid]


def decode_stock_tree(raw):
    if raw is None or len(raw)<16 or raw[:4]!=b'mhtt' or struct.unpack_from('<I',raw,4)[0]!=23:
        raise ValueError('unrecognized Unity 6 serialized type tree wrapper')
    nn,ss=struct.unpack_from('<II',raw,8)
    if nn>10000 or ss>1000000 or len(raw)!=16+nn*32+ss:raise ValueError('invalid type tree length')
    strings=raw[16+nn*32:]
    def st(i):
        return '#'+str(i&0x7fffffff) if i&0x80000000 else strings[i:strings.index(b'\0',i)].decode('utf-8')
    tree=[]
    for i in range(nn):
        _,l,_,t,n,sz,_,m,_=struct.unpack_from('<HBBIIiiiQ',raw,16+32*i)
        tree.append((l,st(t),st(n),sz,m))
    return tree,raw[8:] # legacy compatible node/string table without v23 wrapper

def legacy_tree(name,modern):
    old=list(modern)
    if name=='WeaponPrefab':
        k=next(i for i,x in enumerate(old) if x==(1,'#981','Renderers',-1,0))
        if [x[2] for x in old[k:k+6]]!=['Renderers','#49','#795','#106','m_FileID','m_PathID'] or old[k+3][1]!='PPtr<$Renderer>' or old[k+6][2]!='_originallyEnabledComponents':raise ValueError('unexpected Renderer vector')
        del old[k:k+6]
    elif name=='PreviewPivot':
        k=next(i for i,x in enumerate(old) if x==(1,'IconSettings','Icon',54,32768))
        if old[-3:]!=[(2,'PPtr<$Sprite>','overrideIcon',12,0),(3,'#222','m_FileID',4,8388609),(3,'#814','m_PathID',8,8388609)]:raise ValueError('unexpected overrideIcon schema')
        old[k]=(1,'IconSettings','Icon',42,32768)
        del old[-3:]
    else:raise ValueError('unsupported script')
    return old

def renderer_offset(a,o):
    f=a.reader(o);f.seek(28);astr(f)
    count=i32(f)
    if not 0<=count<=10000:raise ValueError('invalid PoolHistory count')
    for _ in range(count):astr(f)
    count=i32(f)
    if not 0<=count<=10000:raise ValueError('invalid Colliders count')
    f.seek(count*12,1)
    return f.tell()

def defaults_valid(a,o,name):
    b=a.body(o)
    if name=='PreviewPivot':return len(b)==144 and b[-12:]==bytes(12) and b[28:32]==bytes(4)
    off=renderer_offset(a,o)
    return off+4<=len(b) and b[off:off+4]==bytes(4)

def catalog(root):
    refs={};notes=[]
    if root:
        for rel in STOCK_PATHS:
            p=Path(root)/rel
            if not p.is_file():continue
            try:
                z=Bundle(p.read_bytes())
                if not z.revision.startswith('6000.'):continue
                for cab,raw in z.files():
                    if cab.endswith(('.resS','.resource')):continue
                    a=Asset(raw)
                    if a.version!=23:continue
                    for o,go,n in role_objects(a):
                        if not defaults_valid(a,o,n):continue
                        _,_,_,h,r=a.type_records[o.typeindex]
                        modern,blob=decode_stock_tree(r);old=legacy_tree(n,modern)
                        # The target tree and hash are read from this user's installation.
                        script=script_reference(a,o)
                        if script is None:continue
                        identity,_,prop=script_metadata(a,script)
                        candidate=dict(old=old,modern=modern,blob=blob,hash=h,script_identity=identity,script_property_hash=prop)
                        if n in refs and refs[n]!=candidate:raise ValueError(n+' stock type definitions disagree')
                        refs[n]=candidate
                notes.append('Preview schema reference checked: '+p.name)
            except Exception as e:
                notes.append('REVIEW preview schema stock reference '+p.name+': '+str(e))
                # Conflicting stock evidence must not authorize schema edits.
                refs={};break
    if not refs:notes.append('REVIEW preview schema: no verified Unity 6 weapon reference; schema migration unavailable')
    else:notes.append('Verified modern preview schemas: '+', '.join(sorted(refs)))
    return refs,notes

def migrate(a,refs,notes,external_scripts=None,scan=False):
    if not a.tree or a.version not in (21,22) or not refs:return a.b,0
    roles={o.pid:n for o,go,n in role_objects(a,external_scripts)}
    groups={}
    for o in a.objects:groups.setdefault(o.typeindex,[]).append(o)
    replacements={};types={};count=0
    for ti,objects in groups.items():
        ns={roles.get(o.pid) for o in objects}
        if len(ns)!=1 or None in ns:continue
        n=next(iter(ns));ref=refs.get(n)
        if not ref:continue
        if a.trees[ti]==ref['modern']:
            continue
        if a.trees[ti]!=ref['old']:
            notes.append('REVIEW preview schema '+n+': custom layout, preserved');continue
        staged={}
        try:
            for o in objects:
                b=a.body(o)
                if n=='PreviewPivot':
                    if len(b)!=132 or b[28:32]!=bytes(4) or b[96] not in (0,1) or b[124] not in (0,1):raise ValueError('unexpected PreviewPivot serialized data')
                    staged[o.pid]=b+bytes(12)
                else:
                    off=renderer_offset(a,o)
                    if off+4>len(b):raise ValueError('bad renderer insertion offset')
                    # Ensure pointer at the exact pre-migration position after
                    # the two following vectors references a local GameObject.
                    f=a.reader(o);f.seek(off)
                    for _ in range(2):
                        c=i32(f)
                        if not 0<=c<=10000:raise ValueError('bad component vector')
                        f.seek(c*12,1)
                    fid,pid=i32(f),q64(f)
                    if fid!=0 or pid not in a.byid or a.byid[pid].cls!=1:raise ValueError('unverified weapon object')
                    staged[o.pid]=b[:off]+bytes(4)+b[off:]
        except Exception as e:
            notes.append('REVIEW preview schema '+n+': '+str(e));continue
        replacements.update(staged);types[ti]=ref;count+=len(staged)
        notes.append(f'Preview schema {n}: {len(staged)} component(s) migrated; stock default '+('empty Renderers vector' if n=='WeaponPrefab' else 'null Icon.overrideIcon')+'; original values preserved')
    if scan or not count:return a.b,count
    # First rebuild variable-size object data, including object offsets.
    updated=Asset(a.rebuild(replacements))
    # Then replace ONLY verified matching type records. Offsets in the object
    # table are relative to data start and remain valid as metadata grows.
    oldend=updated.headerlen+updated.msize
    if oldend>updated.dataoff or any(updated.b[oldend:updated.dataoff]):raise ValueError('unsupported metadata alignment')
    meta=bytearray(updated.b[:oldend])
    delta=0
    for ti,ref in sorted(types.items(),reverse=True):
        hp,bp,end,_,_=updated.type_records[ti]
        if bp!=hp+16:raise ValueError('unexpected legacy type record')
        repl=ref['hash']+ref['blob']
        delta+=len(repl)-(end-hp)
        meta[hp:end]=repl
    # The type tree string table can have an arbitrary byte length.
    # Re-align the following object table's first PathID to 4 bytes.
    original_after_count=updated.object_count_pos+4
    original_first=(original_after_count+3)//4*4
    after_count=original_after_count+delta
    first=original_first+delta
    if any(meta[after_count:first]):raise ValueError('unexpected object table padding')
    meta[after_count:first]=bytes((-after_count)%4)
    msize=len(meta)-updated.headerlen
    meta=bytearray(pad(bytes(meta)))
    data=updated.b[updated.dataoff:]
    if updated.version==21:struct.pack_into('>4I',meta,0,msize,len(meta)+len(data),updated.version,len(meta))
    else:struct.pack_into('>IQQ',meta,20,msize,len(meta)+len(data),len(meta))
    result=bytes(meta)+data
    check=Asset(result)
    if check.externals!=a.externals or len(check.objects)!=len(a.objects):raise ValueError('preview schema metadata verification failed')
    for ti in range(len(a.trees)):
        expected=types[ti]['modern'] if ti in types else a.trees[ti]
        if check.trees[ti]!=expected:raise ValueError('preview schema tree verification failed')
    for x,y in zip(a.objects,check.objects):
        if (x.pid,x.cls,x.typeindex)!=(y.pid,y.cls,y.typeindex) or check.body(y)!=replacements.get(x.pid,a.body(x)):raise ValueError('preview schema object verification failed')
    return result,count


def align_script_metadata(a,refs,notes,scan=False):
    """Complete the migrated schema's MonoScript property-hash identity.
    Only exact modern trees and identical class/namespace/assembly qualify.
    All consumers of the local MonoScript must have that same modern tree.
    """
    if not a.tree or a.version not in (21,22) or not refs:return a.b,0
    consumers={}
    for o in a.objects:
        if o.cls!=114:continue
        script=script_reference(a,o)
        if script:consumers.setdefault(script.pid,[]).append(o)
    edits={}
    for pid,obs in consumers.items():
        script=a.byid[pid]
        try:
            identity,off,prop=script_metadata(a,script)
            ref=refs.get(identity[1])
            if not ref or identity!=ref.get('script_identity'):continue
            if any(a.trees[o.typeindex]!=ref['modern'] for o in obs):continue
            new=ref['script_property_hash']
            if prop==new:continue
            b=a.body(script);edits[pid]=b[:off]+new+b[off+16:]
            notes.append(f'Preview script {identity[1]}: migrated type tree and MonoScript property hash aligned with verified Unity 6 stock identity')
        except Exception as e:notes.append('REVIEW preview script metadata: '+str(e))
    if scan or not edits:return a.b,len(edits)
    return a.rebuild(edits),len(edits)
