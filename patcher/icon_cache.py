"""Repair mismatched generated item previews, or invalidate stale icon files.

Only SPT's own appdata is touched; no live EFT shared cache, profiles, or
arbitrary images are modified. All original cache bytes are backed up.
"""
from pathlib import Path
import os,re,io
from installer import linked,ensure_game_closed,write_json,backups_root
from PIL import Image
import numpy as np

NAMES={'iconcache','itemiconcache','inventoryiconcache','cacheditemicons','itemicons','inventoryicons'}
SKIP={'profiles','saves','settings','logs','trader','avatar','quest','quests','backup','backups'}
def normalized(s):return ''.join(c for c in s.casefold() if c.isalnum())
def safe_key(p):
    stem=p.stem
    return bool(re.fullmatch(r'(?:-?\d{4,}|[0-9a-fA-F]{16,}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})',stem))
def candidates(installation):
    base=installation.runtime/'user'/'sptappdata'
    if not base.is_dir() or any(linked(p) for p in (base,base.parent,base.parent.parent)):return []
    found=[]
    # Exact cache directory names OR the installation's unlabelled live
    # hash store. Only PNGs with real signatures will be considered later.
    for here,dirs,files in os.walk(base,followlinks=False):
        p=Path(here);rel=p.relative_to(base);depth=len(rel.parts)
        dirs[:]=[d for d in dirs if not linked(p/d) and normalized(d) not in SKIP]
        if depth>=5:dirs[:]=[]
        named=any(normalized(x) in NAMES for x in rel.parts)
        live=bool(rel.parts) and normalized(rel.parts[0])=='live'
        if not named and not live:continue
        for d in files:
            f=p/d
            if linked(f) or not (named or safe_key(f)):continue
            try:
                if f.stat().st_size<32 or f.stat().st_size>20*1024*1024:continue
                with f.open('rb') as handle:
                    if handle.read(8)!=b'\x89PNG\r\n\x1a\n':continue
                found.append(f)
            except OSError:continue
    return sorted(set(found))

def orientation_bytes(path):
    """Return a same-size corrected PNG only for severe axis mismatch.

    A long vertical silhouette inside a wide canvas (or vice versa) is
    independently detected from the alpha mask. Square, near-square,
    opaque and ambiguous icons are not rotated.
    """
    with Image.open(path) as im:
        if im.format!='PNG' or im.width>2048 or im.height>2048:return None
        if 'A' not in im.getbands() and 'transparency' not in im.info:return None
        rgba=im.convert('RGBA');w,h=rgba.size
    if min(w,h)<24 or max(w/h,h/w)<1.55:return None
    alpha=np.asarray(rgba.getchannel('A'));mask=alpha>=48
    yy,xx=np.where(mask)
    if len(xx)<30 or len(xx)>.85*w*h:return None
    left,right=int(xx.min()),int(xx.max())+1;top,bottom=int(yy.min()),int(yy.max())+1
    bw,bh=right-left,bottom-top
    if min(bw,bh)<3 or max(bw,bh)/min(bw,bh)<1.8:return None
    cov=np.cov(np.stack([xx,yy]))
    eig,vec=np.linalg.eigh(cov)
    if eig[1]<3.0*max(eig[0],.01):return None
    axis=vec[:,1]
    wide=w>h
    if wide:
        if abs(axis[1])<.93 or bh<bw*1.8 or bw>w*.62:return None
        # Stock/grip end is usually thicker; orient long silhouette with
        # the thicker end right (muzzle left), as in normal weapon previews.
        a=int(mask[top:top+max(1,bh//3),left:right].sum())
        b=int(mask[bottom-max(1,bh//3):bottom,left:right].sum())
        turn=Image.Transpose.ROTATE_270 if a>=b else Image.Transpose.ROTATE_90
    else:
        if abs(axis[0])<.93 or bw<bh*1.8 or bh>h*.62:return None
        a=int(mask[top:bottom,left:left+max(1,bw//3)].sum())
        b=int(mask[top:bottom,right-max(1,bw//3):right].sum())
        turn=Image.Transpose.ROTATE_90 if a>=b else Image.Transpose.ROTATE_270
    content=rgba.crop((left,top,right,bottom)).transpose(turn)
    scale=min(w*.92/content.width,h*.92/content.height)
    sw,sh=max(1,round(content.width*scale)),max(1,round(content.height*scale))
    content=content.resize((sw,sh),Image.Resampling.LANCZOS)
    result=Image.new('RGBA',(w,h),(0,0,0,0));result.paste(content,((w-sw)//2,(h-sh)//2))
    out=io.BytesIO();result.save(out,format='PNG');return out.getvalue()

def refresh(installation,batch,apply,log):
    found=candidates(installation)
    if not found:
        return {'status':'REVIEW — NO ITEM ICON IMAGES FOUND','summary':'No generated PNG icons in recognized SPT cache paths. No data changed; runtime icon layout remains unverified.','counts':{'cache_folders_moved':0,'cache_icons_rotated':0}}
    if not apply:return {'status':'SCAN — ICON REPAIR AVAILABLE','summary':f'{len(found)} generated PNG icon files','counts':{'cache_folders_moved':0,'cache_icons_rotated':0}}
    ensure_game_closed();backup=backups_root(installation)/('ICON-CACHE-'+batch.name)
    backup.mkdir(parents=True,exist_ok=False)
    journal=backup/'ICON-CACHE-RESTORE.json';moved=[];errors=[];rotated=invalidated=0
    base=installation.runtime/'user'/'sptappdata'
    # Write the full recovery map before touching any icon. On interruption
    # an existing backup file is authoritative, even if the final summary
    # has not yet been written. Avoid an O(n²) per-file JSON rewrite.
    planned=[{'original':str(p),'backup':str(backup/'original'/p.relative_to(base))} for p in found]
    write_json(journal,{'planned':planned,'moved':moved,'complete':False})
    for i,p in enumerate(found):
        dest=backup/'original'/p.relative_to(base);tmp=p.with_name(p.name+'.wtt-icon-tmp')
        try:
            if linked(p) or any(linked(q) for q in p.parents if q==base or base in q.parents):raise ValueError('linked icon path')
            if tmp.exists() or linked(tmp):raise ValueError('unexpected temporary file')
            corrected=orientation_bytes(p)
            # Only recognized generated PNGs are invalidated; mismatch ones
            # are replaced at the SAME cache key so they can be used next launch.
            entry={'original':str(p),'backup':str(dest),'action':'rotated' if corrected else 'invalidate'}
            dest.parent.mkdir(parents=True,exist_ok=True)
            if corrected:tmp.write_bytes(corrected)
            os.replace(p,dest)
            try:
                if corrected:os.replace(tmp,p)
            except OSError:
                os.replace(dest,p);raise
            moved.append(entry)
            if corrected:rotated+=1
            else:invalidated+=1
            if i%100==0:log(f'Icon cache: {i+1}/{len(found)} images checked')
        except Exception as e:
            errors.append(str(p)+': '+str(e));break
        finally:
            if tmp.exists():tmp.unlink()
    write_json(journal,{'planned':planned,'moved':moved,'complete':not errors})
    status='REFRESH READY — TEST IN GAME' if not errors else 'REVIEW — CACHE REPAIR INCOMPLETE'
    log(f'Icon cache: {rotated} orientation mismatches corrected, {invalidated} stale previews backed up for regeneration.')
    return {'status':status,'summary':f'{rotated} misoriented cache images repaired; {invalidated} stale PNG previews backed up for regeneration.'+(' '+ '; '.join(errors) if errors else ''),'counts':{'cache_folders_moved':0,'cache_icons_rotated':rotated,'cache_icons_invalidated':invalidated},'report':str(journal),'backup':str(backup)}
