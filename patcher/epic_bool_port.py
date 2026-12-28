"""Exact-build Epic 5.0.5 nullable boolean migration.

Only applies to the user-supplied original DLL fingerprint, only when
all three actual SPT 5 target members have the verified bool signatures.
No game assemblies, mod assets, or client DLLs are changed.
"""
from hashlib import sha256
import struct
import dnfile
from dncil.cil.body.reader import read_method_body_from_bytes
from managed import rows, sig, scope, fullname, surface, version, supported_target_version

ORIGINAL_SHA256 = "ebe7546b08620fd8b8a875497084f9e463b2931be88beeb68eda640cb5cf2f19"
CORE = "SPTarkov.Server.Core"
TABLES = CORE + ".Models.Eft.Common.Tables."
NULL_BOOL = (21, (17, "System.Nullable`1"), (2,))
SET_OLD = (32, 0, 1, (NULL_BOOL,))
GET_OLD = (32, 0, NULL_BOOL, ())
SET_NEW = (32, 0, 1, (2,))
GET_NEW = (32, 0, 2, ())
# MemberRef row indices refer to the exact fingerprint above.
CHANGES = (
    (0x9e, TABLES+"TemplateItemProperties", "set_CanSellOnRagfair", SET_OLD, SET_NEW, bytes.fromhex("20010102")),
    (0x9f, TABLES+"TemplateItemProperties", "set_ExaminedByDefault", SET_OLD, SET_NEW, bytes.fromhex("20010102")),
    (0xd4, TABLES+"Slot", "get_Required", GET_OLD, GET_NEW, bytes.fromhex("200002")),
)

def _method(pe, type_name, name):
    matches = [r.row for t in rows(pe,"TypeDef") if fullname(t,pe)==type_name
               for r in t.MethodList if str(r.row.Name)==name and r.row.Rva]
    if len(matches)!=1:raise ValueError("Epic boolean migration: uncertain method identity "+name)
    return matches[0]

def _body(pe, m):
    return read_method_body_from_bytes(pe.get_data(m.Rva,65536))

def _branch(offset, target):
    """CIL br.s with its displacement relative to the next instruction."""
    return b"\x2b"+struct.pack("b",target-(offset+2))

def _replace(data, off, old, new):
    if len(new)!=len(old) or data[off:off+len(old)]!=old:
        raise ValueError("Epic boolean migration: exact byte validation failed")
    data[off:off+len(old)]=new

def _calls(pe, wanted):
    found={k:[] for k in wanted}
    for t in rows(pe,"TypeDef"):
        for q in t.MethodList:
            m=q.row
            if not m.Rva:continue
            for i in _body(pe,m).instructions:
                k=getattr(i.operand,"value",None)
                if k in found:
                    found[k].append((fullname(t,pe),str(m.Name),i.offset,i.opcode.name))
    return found

def _replace_blob(pe, out, refs, ix, encoded):
    actual=refs[ix[0]-1]
    idx=actual.struct.Signature_BlobIndex
    old=bytes(actual.Signature.__data__)
    if old[0]!=len(old)-1 or len(encoded)+1>len(old):
        raise ValueError("Epic boolean migration: unexpected signature blob encoding")
    # No other metadata table entry may reference any byte in the old blob.
    uses=[]
    for tab in pe.net.mdtables.tables.values():
        for n,r in enumerate(tab.rows,1):
            for field,v in vars(r.struct).items():
                if field.endswith("_BlobIndex") and isinstance(v,int) and idx<=v<idx+len(old):
                    uses.append((tab.name,n,field,v))
    if sorted(uses)!=sorted(("MemberRef",n,"Signature_BlobIndex",idx) for n in ix):
        raise ValueError("Epic boolean migration: signature blob is shared unexpectedly")
    # The shortened blob is followed by zero-length heap entries, so every
    # subsequent blob starts at its original offset. No metadata relocation.
    new=bytes([len(encoded)])+encoded
    new+=bytes(len(old)-len(new))
    _replace(out,pe.net.blobs.file_offset+idx,old,new)

def _check_target(targets):
    dst=targets.get(CORE)
    if dst is None:raise ValueError("Epic boolean migration requires the actual SPT 5.0 Core assembly")
    if not supported_target_version(CORE,version(rows(dst,"Assembly")[0])):
        raise ValueError("Epic boolean migration requires SPT 5.0 Core")
    _,members=surface(dst)
    missing=[]
    for _,owner,name,before,after,_ in CHANGES:
        if (name,after) not in members.get(owner,set()):
            actual=sorted(str(s) for n,s in members.get(owner,set()) if n==name)
            missing.append(owner+"."+name+" (actual signature(s): "+str(actual)+")")
    if missing:
        raise ValueError("Epic boolean migration: expected SPT 5 bool members not verified: "+"; ".join(missing))

def repair(data, targets):
    """Return (possibly changed bytes, evidence notes). Never bypass validation."""
    if sha256(data).hexdigest()!=ORIGINAL_SHA256:
        # Already migrated or unknown source. Let the normal strict checker
        # validate it without guessing any IL offsets.
        return data,[]
    _check_target(targets)
    p=dnfile.dnPE(data=data)
    if p.net is None or p.net.struct.Flags!=1:
        raise ValueError("Epic boolean migration: expected unsigned IL assembly")
    refs=rows(p,"MemberRef")
    for rid,owner,name,before,after,_ in CHANGES:
        r=refs[rid-1]
        if str(r.Name)!=name or fullname(r.Class.row)!=owner or scope(r.Class.row)!=CORE or sig(p,r)!=before:
            raise ValueError("Epic boolean migration: original MemberRef not verified")
    item="EpicsAIO.Edits.BaseGameItemEdits"
    loot="EpicsAIO.Edits.BaseGameLootEdits"
    e=_method(p,item,"EditFilters")
    l=_method(p,loot,"RemoveOptionalPresetBranches")
    expected={
        0x0a00009e:[(item,"EditFilters",0x54be,"callvirt")],
        0x0a00009f:[(item,"EditFilters",0x54d0,"callvirt")],
        0x0a0000d4:[(loot,"RemoveOptionalPresetBranches",0x1e4,"call")],
    }
    if _calls(p,expected)!=expected:
        raise ValueError("Epic boolean migration: unexpected uses of changed members")
    out=bytearray(data)
    base=p.get_offset_from_rva(e.Rva)
    # Each setter already loads false just before constructing Nullable<bool>.
    # Remove only that constructor so the actual bool remains on the stack.
    for offset in (0x54b9,0x54cb):
        _replace(out,base+offset,bytes.fromhex("739d00000a"),bytes(5))
    base=p.get_offset_from_rva(l.Rva)
    # Both conditional-null paths used to push default Nullable<bool> and
    # branch to the lifted equality expression. Route them to a pop/false
    # block. Non-null Slot.Required is compared directly to false. The
    # pre-existing null-props and missing-template branches remain intact.
    for offset in (0x1a9,0x1e2):
        _replace(out,base+offset,_branch(offset,0x1e9),_branch(offset,0x1ee))
    original=bytes.fromhex("1311161312121128d500000a1112fe01121128d600000a5f")
    assert len(original)==0x201-0x1e9
    replacement=b"\x16\xfe\x01"+_branch(0x1ec,0x204)+b"\x26\x16"+_branch(0x1f0,0x204)
    replacement+=bytes(len(original)-len(replacement))
    _replace(out,base+0x1e9,original,replacement)
    _replace_blob(p,out,refs,(0x9e,0x9f),CHANGES[0][-1])
    _replace_blob(p,out,refs,(0xd4,),CHANGES[2][-1])
    new=dnfile.dnPE(data=bytes(out))
    if len(out)!=len(data) or len(rows(new,"MethodDef"))!=len(rows(p,"MethodDef")):
        raise ValueError("Epic boolean migration: structure changed")
    # Verify that only the three intended MemberRef signatures changed.
    nrefs=rows(new,"MemberRef")
    if len(nrefs)!=len(refs):raise ValueError("Epic boolean migration: MemberRef count changed")
    intended={i:enc for i,_,_,_,_,enc in CHANGES}
    for i,(old,r) in enumerate(zip(refs,nrefs),1):
        if str(r.Name)!=str(old.Name) or r.Signature.value!=intended.get(i,old.Signature.value):
            raise ValueError("Epic boolean migration: unrelated reference changed")
    if _calls(new,expected)!=expected:raise ValueError("Epic boolean migration: call sites changed")
    for name,m in ((item,e),(loot,l)):
        nn=_method(new,name,str(m.Name))
        oldbody=_body(p,m);body=_body(new,nn)
        if body.code_size!=oldbody.code_size or body.header_size!=oldbody.header_size or [vars(h) for h in body.exception_handlers]!=[vars(h) for h in oldbody.exception_handlers]:
            raise ValueError("Epic boolean migration: method layout changed")
        starts={i.offset for i in body.instructions}
        for i in body.instructions:
            if i.opcode.name.startswith(("br","beq","bne","bge","bgt","ble","blt","leave")) and isinstance(i.operand,int) and i.operand not in starts:
                raise ValueError("Epic boolean migration: invalid branch target")
    return bytes(out),[
        "Verified actual SPT 5.0 bool signatures for all three previously incompatible properties.",
        "Migrated CanSellOnRagfair and ExaminedByDefault setters without changing their false values.",
        "Migrated Slot.Required condition, preserving null-slot/null-list as false and optional slot as true.",
        "Validated exact source fingerprint, call sites, signature blobs, method sizes, and branch targets.",
    ]
