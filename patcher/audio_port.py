"""Convert legacy loop + tail recordings into per-shot PCM while retaining original resource bytes."""
from __future__ import annotations
import io,struct,hashlib,math
from pathlib import Path
import numpy as np
from pyvgmstream import decode_buffer_to_wav_bytes,DecodeConfig,SampleFormat
import wave
from binary import *
KNOWN_PERIOD={'uzi':.100,'mdr308':.092,'avt':.080,'akm':.100,'pkm':.092,'dp28':.100,'type64':.140,'mcx':.06667}
KNOWN_CUT={'uzi':.092,'mdr308':.083,'avt':.072,'akm':.089,'pkm':.083,'dp28':.091,'type64':.126,'mcx':.058}
PLAYER_FIELDS=['AdditionalSounds','MainSounds','Body','Tail','Doublet','BodySilenced','TailSilenced','DoubletSilenced','Non_auto']
BANK_FIELDS=['CustomLength','BaseVolume','BasePitch','DeltaVolume','DeltaPitch','Rolloff','IgnoreOcclusion','Physical','HasEnvironment','SourceType','AllowLimitedPlay','_clipLiength','Environments','BlendOptions']
def fields(a,o):return [n for l,t,n,s,m in a.trees[o.typeindex] if l==1 and not n.startswith('#')]
def script_name(a,fid,sid,external_scripts):
 if fid==0:return a.scripts().get(sid)
 if 0<fid<=len(a.externals):return (external_scripts or {}).get(a.externals[fid-1].rsplit('/',1)[-1],{}).get(sid)
 return None
def parse(a,external_scripts=None):
 scripts=a.scripts();clips={};banks={};players=[]
 for o in a.objects:
  f=a.reader(o)
  if o.cls==83:
   nm=astr(f);pos=f.tell();load,ch,sr,bits,sec=struct.unpack('<iiiif',f.read(20));f.seek(pos+32);src=astr(f);rp=f.tell();off,size,fmt=struct.unpack('<QQi',f.read(20))
   if f.tell()!=o.size:continue
   clips[o.pid]=dict(o=o,name=nm,pos=pos,ch=ch,sr=sr,bits=bits,sec=sec,src=src,rp=rp,off=off,size=size,fmt=fmt)
  elif o.cls==114:
   f.seek(16);fid=i32(f);sid=q64(f)
   script=scripts.get(sid) if fid==0 else script_name(a,fid,sid,external_scripts)
   if script not in ('SoundBank','WeaponSoundPlayer'):continue
   f.seek(28);nm=astr(f)
   if script=='SoundBank':
    if fields(a,o)!=BANK_FIELDS:raise ValueError('unsupported SoundBank schema')
    custom=read(f,'<f');f.read(40);lp=f.tell();duration=read(f,'<f');env=[]
    for _ in bounds(u32(f),10):
     dist=[]
     for _ in bounds(u32(f),20):dist.append([(i32(f),q64(f)) for _ in bounds(u32(f),500)])
     env.append(dist)
    if len(f.read())!=12:raise ValueError('unexpected SoundBank tail')
    banks[o.pid]=dict(o=o,name=nm,custom=custom,lp=lp,length=duration,env=env)
   else:
    if fields(a,o)!=PLAYER_FIELDS:raise ValueError('unsupported WeaponSoundPlayer schema')
    for _ in range(2):
     for _ in bounds(u32(f),1000):
      astr(f);f.read(8);f.read(u32(f)*12)
    rs=[(i32(f),q64(f)) for _ in range(6)];nonauto=read(f,'<B')
    if nonauto not in (0,1) or len(f.read())!=3:raise ValueError('unexpected WeaponSoundPlayer layout')
    players.append((o,rs,nonauto))
 return clips,banks,players
def fsb_decode(r,clip):
 if r[:4]!=b'FSB5' or len(r)<96:raise ValueError('unsupported audio resource')
 w=decode_buffer_to_wav_bytes(r,filename_hint='clip.fsb',config=DecodeConfig(sample_format=SampleFormat.PCM16,ignore_loop=True))
 with wave.open(io.BytesIO(w)) as f:
  n=f.getnframes();s=f.getframerate();ch=f.getnchannels()
  if (s,ch,f.getsampwidth())!=(clip['sr'],clip['ch'],2):raise ValueError('audio decoder metadata mismatch')
  return np.frombuffer(f.readframes(n),'<i2').reshape(-1,ch).copy()
def encode(x,sr):
 if x.ndim!=2 or x.shape[1] not in (1,2) or sr not in (32000,44100,48000,24000,22050,16000,11025):raise ValueError('unsupported PCM format')
 rates={32000:7,44100:8,48000:9,24000:6,22050:5,16000:4,11025:3}
 pcm=x.astype('<i2').tobytes();payload=pad(pcm,32)
 head=bytearray(60);struct.pack_into('<4s6I',head,0,b'FSB5',1,1,36,0,len(payload),2);head[36:52]=hashlib.md5(pcm).digest()
 desc=(len(x)<<34)|(rates[sr]<<1)|((x.shape[1]-1)<<5)
 result=bytes(head)+struct.pack('<Q',desc)+bytes(28)+payload
 chk=fsb_decode(result,dict(sr=sr,ch=x.shape[1]))
 if not np.array_equal(chk,x):raise ValueError('PCM round-trip mismatch')
 return result
def envelope(x,sr):
 h=max(1,sr//200);n=len(x)//h
 if n<80:return None
 y=x[:n*h].reshape(n,h,-1).astype(np.float32)/32768
 return np.sqrt(np.mean(y*y,axis=(1,2))),h/sr
def periodicity(x,sr):
 p=envelope(x,sr)
 if p is None:return []
 v,dt=p;v=v-v.mean();r=np.correlate(v,v,mode='full')[len(v)-1:];r=r/max(float(r[0]),1e-10)
 result=[]
 for j in range(max(3,round(.05/dt)),min(len(r)//3,round(.25/dt))):
  if r[j]>=r[j-1] and r[j]>r[j+1]:
   r2=max(r[max(0,2*j-1):min(len(r),2*j+2)])
   result.append((j*dt,float(r[j]),float(r2)))
 return result
def resample_tail(x, source_rate, target_rate):
 """Band-limited resampling of the original tail, preserving channel layout.
 The loop's native sample rate and first recorded transient stay untouched."""
 if source_rate==target_rate:return x
 if x.ndim!=2 or x.shape[1] not in (1,2) or not len(x):
  raise ValueError('unsupported tail channel layout')
 if not 8000<=source_rate<=192000 or not 8000<=target_rate<=192000:
  raise ValueError('unsupported tail sample rate')
 n=round(len(x)*target_rate/source_rate)
 if not 0<n<=target_rate*60:raise ValueError('unsupported tail duration')
 # 64-tap Hann-windowed sinc low-pass interpolation, blockwise for bounded RAM.
 # A lower cutoff prevents aliasing when reducing the sample rate.
 radius=32
 offsets=np.arange(-radius+1,radius+1,dtype=np.int64)
 cutoff=min(1.0,target_rate/source_rate)*0.95
 out=np.empty((n,x.shape[1]),dtype=np.int16)
 for start in range(0,n,4096):
  end=min(n,start+4096)
  times=np.arange(start,end,dtype=np.float64)*source_rate/target_rate
  centers=np.floor(times).astype(np.int64)
  indices=centers[:,None]+offsets[None,:]
  delta=times[:,None]-indices
  window=np.where(np.abs(delta)<radius,.5+.5*np.cos(np.pi*delta/radius),0.0)
  weights=cutoff*np.sinc(cutoff*delta)*window
  weights/=weights.sum(axis=1,keepdims=True)
  samples=x[np.clip(indices,0,len(x)-1)].astype(np.float64)
  values=np.einsum('ij,ijk->ik',weights,samples)
  out[start:end]=np.clip(np.rint(values),-32768,32767).astype(np.int16)
 return out

def cut(x,t,sr,period,cut_sec):
 n=round(sr*cut_sec);cross=round(sr*.006)
 if not 0<cross<n<len(x) or len(t)<cross:raise ValueError('invalid shot interval')
 b=x[:n].astype(np.float32);tail=t.astype(np.float32)
 m=np.linspace(0,1,cross,dtype=np.float32)[:,None]
 out=np.concatenate([b[:-cross],b[-cross:]*(1-m)+tail[:cross]*m,tail[cross:]])
 end=min(len(out),round(sr*.010));out[-end:]*=np.linspace(1,0,end,dtype=np.float32)[:,None]
 result=np.clip(np.rint(out),-32768,32767).astype('<i2')
 if not np.array_equal(result[:n-cross],x[:n-cross]):raise ValueError('original transient changed')
 return result
def short_attack_pair(x,sr):
 # Detect two separated, comparably strong high-frequency attack groups.
 # Reverberation alone usually falls below this ratio; require cross-clip
 # consensus before changing a non-periodic short recording.
 h=max(1,sr//500);n=min(len(x)//h,250)
 if n<80:return None
 y=x[:n*h].astype(np.float32)/32768
 high=np.diff(y,axis=0,prepend=y[:1]);e=np.sqrt(np.mean(high.reshape(n,h,-1)**2,axis=(1,2)))
 peak=float(np.max(e))
 if peak<.002:return None
 tops=[i for i in range(n) if e[i]>=.28*peak and e[i]>=max(e[max(0,i-4):i+5])]
 groups=[]
 for i in tops:
  if groups and (i-groups[-1][-1])*h/sr<=.032:groups[-1].append(i)
  else:groups.append([i])
 if len(groups)<2:return None
 first=groups[0];a=max(first,key=lambda i:e[i])
 if a*h/sr>.035:return None
 for g in groups[1:]:
  b=max(g,key=lambda i:e[i]);period=(b-a)*h/sr
  if not .045<=period<=.19:continue
  if float(e[b])<.76*float(e[a]):continue
  if g[0]*h/sr<.042:continue
  quiet=e[first[-1]+1:g[0]]
  if len(quiet)<3 or float(np.min(quiet))>.25*float(e[b]):continue
  cut_sec=max(.025,g[0]*h/sr-.009)
  if cut_sec>period+.010:continue
  return period,cut_sec
 return None

def choose_period(decoded,bank_name,prior_only=False):
 # Prefer measured fundamental cadence. Family names are hints only, since
 # mod authors often clone a stock bank and replace its actual recordings.
 family=bank_name.split('_')[0].lower();votes=[]
 for c,t,x,y in decoded:
  peaks=periodicity(x,c['sr']);good=[]
  if family in KNOWN_PERIOD:
   expect=KNOWN_PERIOD[family]
   good=[v for v in peaks if abs(v[0]-expect)<=.012 and v[1]>=.20 and v[2]>=.15]
  if good:
   votes.append(min(good,key=lambda v:abs(v[0]-expect))[0]);continue
  good=[v for v in peaks if v[1]>=.50 and v[2]>=.35]
  if good:
   best=max(v[1] for v in good)
   votes.append(min(v[0] for v in good if v[1]>=best-.12))
 if not prior_only and votes and len(votes)>=min(2,len(decoded)):
  med=float(np.median(votes));agree=[v for v in votes if abs(v-med)<max(.008,.1*med)]
  if len(decoded)==1 or len(agree)>=max(2,math.ceil(len(votes)*.65)):
   cut_sec=KNOWN_CUT[family] if family in KNOWN_PERIOD and abs(med-KNOWN_PERIOD[family])<=.012 else max(.03,med-.009)
   return med,cut_sec,'periodic waveform'
 # Short burst recordings do not produce a reliable second autocorrelation
 # harmonic. Require consistent separated high-frequency attacks in at least
 # three different original loop clips (never guess from filename alone).
 short=[short_attack_pair(x,c['sr']) for c,t,x,y in decoded if 'loop' in c['name'].lower()]
 short=[x for x in short if x]
 if len(short)>=3 and len(short)>=math.ceil(len(decoded)*.75):
  period=float(np.median([p for p,_ in short]))
  cut_sec=min(cut for p,cut in short)
  if all(abs(p-period)<=.009 for p,_ in short):
   return period,cut_sec,'consistent short-burst attacks'
 raise ValueError('no confident repeated-shot waveform (may already be per-shot)')

def align_channels(x,channels):
 if x.shape[1]==channels:return x
 if x.shape[1]==1 and channels==2:return np.repeat(x,2,axis=1)
 if x.shape[1]==2 and channels==1:return np.rint(x.astype(np.float32).mean(axis=1,keepdims=True)).astype(np.int16)
 raise ValueError('unsupported body/tail channel layout')

def body_only(x,sr,cut_sec):
 # A tail-less legacy loop cannot retain reverberation that was never
 # supplied. Keep its actual first attack and fade before the next shot.
 n=round(sr*cut_sec)
 if not 0<n<len(x):raise ValueError('invalid body-only shot interval')
 out=x[:n].copy();fade=min(len(out)//3,max(1,round(sr*.012)))
 out[-fade:]=np.rint(out[-fade:].astype(np.float32)*np.linspace(1,0,fade)[:,None]).astype(np.int16)
 return out

def clip_key(name):
 import re
 # Keep environment/distance/suppression and variant identity; strip only
 # role tokens. No substring match to unrelated weapon sounds.
 return re.sub('[^a-z0-9]','',re.sub(r'(?i)(loop|tail|main|body|single|shot)','',name))

def own_pcm(c,raw,x):
 # Exact encoder fingerprint: FSB5 header, format, sample descriptor,
 # PCM length/padding and the MD5 stored by the patcher's encode().
 if c['fmt']!=0 or len(raw)<96:return False
 pcm=x.astype('<i2').tobytes();payload=pad(pcm,32)
 head=bytearray(60);struct.pack_into('<4s6I',head,0,b'FSB5',1,1,36,0,len(payload),2);head[36:52]=hashlib.md5(pcm).digest()
 rates={32000:7,44100:8,48000:9,24000:6,22050:5,16000:4,11025:3}
 if c['sr'] not in rates:return False
 desc=(len(x)<<34)|(rates[c['sr']]<<1)|((x.shape[1]-1)<<5)
 return raw==bytes(head)+struct.pack('<Q',desc)+bytes(28)+payload
def patch(a,resources,edits,notes,scan=False,bank_pairs=(),delegated=(),external_scripts=None,blocked_bodies=(),preserved_pcm=None):
 if not a.tree or not (bank_pairs or external_scripts or any(o.cls==115 and a.name(o)=='WeaponSoundPlayer' for o in a.objects)):return 0,{}
 try:clips,banks,players=parse(a,external_scripts)
 except (ValueError,struct.error) as e:notes.append('REVIEW audio schema: '+str(e));return 0,{}
 count=0;resmods={}
 candidates=set(tuple(p) for p in bank_pairs)
 for player,refs,nonauto in players:
  for i in (0,3):
   fid,pid=refs[i];tfid,tpid=refs[i+1]
   if not pid:continue
   if fid or tfid:
    if (fid,pid,tfid,tpid) in delegated:notes.append(f'External firing bank {pid}: checked through declared dependency owner.')
    else:notes.append(f'REVIEW audio {pid}: external/missing legacy body or tail bank; no verified owner pair')
    continue
   candidates.add((pid,tpid))
 bybody={}
 for pid,tpid in candidates:bybody.setdefault(pid,set()).add(tpid)
 for pid,tpid in sorted(candidates):
  try:
   if pid in blocked_bodies or len(bybody[pid])>1:raise ValueError('shared firing bank has conflicting tail references')
   if pid not in banks:raise ValueError('missing firing body bank')
   bank=banks[pid];tb=banks.get(tpid)
   if bank['custom']!=0:raise ValueError('custom bank length')
   options={};needed=set();alltails=set()
   if tb:
    for env in tb['env']:
     for dist in env:
      for tf,tp in dist:
       if tp and tf==0 and tp in clips:alltails.add(tp)
   for ei,env in enumerate(bank['env']):
    for di,dist in enumerate(env):
     td=tb['env'][ei][di] if tb and ei<len(tb['env']) and di<len(tb['env'][ei]) else []
     for ki,(cf,cp) in enumerate(dist):
      if not cp:continue
      if cf or cp not in clips:raise ValueError('external audio clip')
      needed.add(cp);options.setdefault(cp,set())
      if td:
       tf,tp=td[min(ki,len(td)-1)]
       if tp and tf==0 and tp in clips:options[cp].add(tp)
   if not needed:raise ValueError('empty body bank')
   if any(cp in edits for cp in needed) or pid in edits:raise ValueError('shared firing bank already edited')
   def raw(c):
    rname=c['src'].rsplit('/',1)[-1];r=resources.get(rname)
    if r is None or not 0<=c['off']<=len(r)-c['size']:raise ValueError('missing local audio resource')
    return r[c['off']:c['off']+c['size']]
   decoded=[];already=[];fallback=[];aligned=[]
   for cp in sorted(needed):
    c=clips[cp]
    if c['bits']!=16 or c['ch'] not in (1,2):raise ValueError('unsupported body format')
    body=raw(c);pcm=fsb_decode(body,c)
    already.append(own_pcm(c,body,pcm))
    if already[-1] and preserved_pcm is not None:preserved_pcm.add(cp)
    choices=options[cp];exact=[i for i in (choices or alltails) if clip_key(clips[i]['name'])==clip_key(c['name'])]
    tp=None
    if len(exact)==1:tp=exact[0]
    elif len(choices)==1:tp=next(iter(choices))
    elif len(choices)>1:
     # Equal encoded clips are a proven shared tail, even when IDs differ.
     hashes={hashlib.sha256(raw(clips[i])).digest() for i in choices}
     if len(hashes)==1:tp=min(choices)
    elif len(alltails)==1:tp=next(iter(alltails))
    t=clips.get(tp);tail=None
    if t and t['bits']==16 and t['ch'] in (1,2):
     tail=fsb_decode(raw(t),t)
     if c['ch']!=t['ch'] or c['sr']!=t['sr']:aligned.append(c['name'])
    else:t=None
    if t is None:fallback.append(c['name'])
    decoded.append((c,t,pcm,tail))
   # The exact encoder fingerprint proves these are patcher-generated
   # bytes, not unprocessed legacy source recordings. Never append another
   # tail or re-cut them. A reverberating tail can mimic a second attack.
   # Keep earlier outputs intact and flag suspicious prior conversions;
   # a fresh original backup is needed for a different repair.
   remaining=[item for item,done in zip(decoded,already) if not done]
   preserved=[len(x)/c['sr'] for (c,t,x,y),done in zip(decoded,already) if done]
   prior_only=False
   if not remaining:
    try:choose_period(decoded,bank['name'],prior_only=True)
    except ValueError:
     notes.append(f'{bank["name"]}: {len(already)} previously converted recordings verified and preserved')
    else:
     notes.append(f'REVIEW audio {bank["name"]}: earlier converted PCM may contain a second attack; preserved to avoid duplicate tail conversion; compare original backup in game')
    continue
   if preserved:notes.append(f'{bank["name"]}: preserving {len(preserved)} independently verified previously converted clip(s)')
   try:period,cut_sec,reason=choose_period(remaining,bank['name'],prior_only=prior_only)
   except ValueError as e:
    notes.append(f'REVIEW audio {bank["name"]}: {e}; {len(remaining)} recordings examined and preserved');continue
   # Do not cut a one-shot outlier merely because other variants loop:
   # use independent cadence or short-burst evidence for each variant.
   eligible=[]
   for c,t,x,y in remaining:
    peaks=periodicity(x,c['sr'])
    strong=any(abs(v[0]-period)<=max(.012,period*.12) and v[1]>=.20 and v[2]>=.15 for v in peaks)
    burst=short_attack_pair(x,c['sr']) if reason=='consistent short-burst attacks' else None
    if strong or (burst and abs(burst[0]-period)<=.009):
     eligible.append((c,t,x,y))
    else:
     preserved.append(len(x)/c['sr']);notes.append(f'REVIEW audio {c["name"]}: insufficient individual repeated-shot evidence; retained')
   if not eligible:continue
   decoded=eligible
   fallback=[c['name'] for c,t,x,y in decoded if not t]
   aligned=[c['name'] for c,t,x,y in decoded if t and (c['sr']!=t['sr'] or c['ch']!=t['ch'])]
   if aligned:notes.append(f'{bank["name"]}: {len(aligned)} matched original tails need sample-rate/channel alignment')
   if fallback:notes.append(f'REVIEW audio {bank["name"]}: {len(fallback)} proven loops lack a unique matched tail; first original shot only, ambience may be shorter')
   if scan:
    count+=len(decoded);notes.append(f'{bank["name"]}: {len(decoded)} original clip(s) convertible, measured cadence {period*1000:.1f} ms ({reason})');continue
   staged={};res_stage={};dur=list(preserved)
   for c,t,x,y in decoded:
    samples=cut(x,resample_tail(align_channels(y,c['ch']),t['sr'],c['sr']),c['sr'],period,cut_sec) if t else body_only(x,c['sr'],cut_sec);fsb=encode(samples,c['sr']);sec=len(samples)/c['sr'];dur.append(sec)
    name=c['src'].rsplit('/',1)[-1]
    if name not in res_stage:res_stage[name]=bytearray(resmods.get(name,resources[name]))
    rr=res_stage[name];rr.extend(bytes((-len(rr))%32));where=len(rr);rr.extend(fsb)
    obj=bytearray(a.body(c['o']));struct.pack_into('<i',obj,c['pos'],0);struct.pack_into('<f',obj,c['pos']+16,sec);struct.pack_into('<QQi',obj,c['rp'],where,len(fsb),0);staged[c['o'].pid]=bytes(obj)
   obj=bytearray(a.body(bank['o']));struct.pack_into('<f',obj,bank['lp'],max(dur));staged[pid]=bytes(obj)
   edits.update(staged);resmods.update({k:bytes(v) for k,v in res_stage.items()});count+=len(decoded);notes.append(f'{bank["name"]}: {len(decoded)} original recordings converted, measured cadence {period*1000:.1f} ms ({reason})')
  except Exception as e:notes.append(f'REVIEW audio {banks.get(pid,{}).get("name",str(pid))}: {e}')
 return count,resmods
