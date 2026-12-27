"""Bounded UnityFS and serialized asset readers. Only supported formats are changed."""
from __future__ import annotations
import io,struct,lzma,hashlib
from dataclasses import dataclass
import lz4.block
def read(f,fmt):
 n=struct.calcsize(fmt);b=f.read(n)
 if len(b)!=n:raise ValueError('truncated binary data')
 return struct.unpack(fmt,b)[0]
def i32(f):return read(f,'<i')
def u32(f):return read(f,'<I')
def q64(f):return read(f,'<q')
def align(f,n=4):f.seek((f.tell()+n-1)//n*n)
def pad(b,n=16):return b+b'\0'*((-len(b))%n)
def cstr(f):
 b=bytearray()
 while True:
  c=f.read(1)
  if not c:raise ValueError('unterminated string')
  if c==b'\0':return b.decode('utf-8','strict')
  b+=c
  if len(b)>1_000_000:raise ValueError('oversized string')
def astr(f):
 n=i32(f)
 if not 0<=n<=2_000_000:raise ValueError('invalid aligned string')
 b=f.read(n)
 if len(b)!=n:raise ValueError('truncated string')
 align(f);return b.decode('utf-8','strict')
def sstr(s):b=s.encode();return pad(struct.pack('<i',len(b))+b,4)
def bounds(n,maxn=1_000_000):
 if n<0 or n>maxn:raise ValueError('invalid count')
 return range(n)
def decompress(b,n,kind):
 if kind==0:r=b
 elif kind in (2,3):r=lz4.block.decompress(b,uncompressed_size=n)
 elif kind==1:
  prop=b[0];ds=struct.unpack_from('<I',b,1)[0];d=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=ds,lc=prop%9,lp=(prop//9)%5,pb=prop//45)])
  r=d.decompress(b[5:],max_length=n)
 else:raise ValueError('unsupported Unity compression '+str(kind))
 if len(r)!=n:raise ValueError('decompressed size mismatch')
 return r
def compress(b,kind,props=None):
 if kind==0:return b
 if kind in (2,3):return lz4.block.compress(b,mode='fast',store_size=False)
 if kind==1:
  if props is None:raise ValueError('missing LZMA props')
  prop=props[0];ds=struct.unpack_from('<I',props,1)[0]
  return props+lzma.compress(b,format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=ds,lc=prop%9,lp=(prop//9)%5,pb=prop//45,mode=lzma.MODE_FAST,nice_len=32,mf=lzma.MF_HC3)])
 raise ValueError('unsupported compression')
class Bundle:
 def __init__(self,b):
  f=io.BytesIO(b)
  if cstr(f)!='UnityFS':raise ValueError('not UnityFS')
  self.version=read(f,'>I');self.engine=cstr(f);self.revision=cstr(f)
  length=read(f,'>Q');cs=read(f,'>I');us=read(f,'>I');self.flags=read(f,'>I')
  if length!=len(b):raise ValueError('bad bundle length')
  if self.version>=7:align(f,16)
  start=f.tell()
  if self.flags&128:f.seek(length-cs)
  info=io.BytesIO(decompress(f.read(cs),us,self.flags&63))
  self.hash=info.read(16)
  self.blocks=[(read(info,'>I'),read(info,'>I'),read(info,'>H')) for _ in bounds(read(info,'>I'))]
  self.nodes=[(read(info,'>Q'),read(info,'>Q'),read(info,'>I'),cstr(info)) for _ in bounds(read(info,'>I'))]
  self.trailing=info.read()
  if self.flags&128:f.seek(start)
  if self.flags&512:align(f,16)
  self.compressed=[f.read(c) for n,c,fl in self.blocks]
  if f.tell()!=length-(cs if self.flags&128 else 0):raise ValueError('unexpected bundle trailer')
  self.raw=b''.join(decompress(c,n,fl&63) for (n,_,fl),c in zip(self.blocks,self.compressed))
  if any(o+n>len(self.raw) for o,n,_,_ in self.nodes):raise ValueError('bad bundle node')
 def files(self):return [(name,self.raw[o:o+n]) for o,n,_,name in self.nodes]
 def rebuild(self,changes):
  if self.hash!=bytes(16) or self.trailing:raise ValueError('nonzero archive hash or unknown trailer, not safe to rewrite')
  if self.version not in (6,7,8) or self.flags not in (0x243,0x242,0x240,0x43,0x42,0x40,0xc3,0xc2,0xc0,0x2c3,0x2c2,0x2c0):raise ValueError('unsupported archive flags')
  out=bytearray();nodes=[];last=0
  for o,n,fl,name in self.nodes:
   if o<last:raise ValueError('overlapping/out-of-order nodes')
   out.extend(self.raw[last:o]);r=changes.get(name,self.raw[o:o+n]);nodes.append((len(out),len(r),fl,name));out.extend(r);last=o+n
  out.extend(self.raw[last:]);raw=bytes(out)
  chunks=[];blocks=[];pos=0
  # Retain original compression flags and block boundaries; extend final block if needed.
  for idx,((n,c,fl),orig) in enumerate(zip(self.blocks,self.compressed)):
   size=len(raw)-pos if idx==len(self.blocks)-1 else min(n,len(raw)-pos)
   if size<=0:raise ValueError('archive shrank beyond block boundaries')
   chunk=raw[pos:pos+size];packed=orig if size==n and chunk==self.raw[pos:pos+size] else compress(chunk,fl&63,orig[:5] if fl&63==1 else None);pos+=size;chunks.append(packed);blocks.append((size,len(packed),fl))
  if pos!=len(raw):raise ValueError('block coverage mismatch')
  info=self.hash+struct.pack('>I',len(blocks))+b''.join(struct.pack('>IIH',*x) for x in blocks)+struct.pack('>I',len(nodes))
  info+=b''.join(struct.pack('>QQI',o,n,fl)+name.encode()+b'\0' for o,n,fl,name in nodes)
  packed_info=compress(info,self.flags&63)
  pre=b'UnityFS\0'+struct.pack('>I',self.version)+self.engine.encode()+b'\0'+self.revision.encode()+b'\0'
  def construct(size):
   header=pre+struct.pack('>QIII',size,len(packed_info),len(info),self.flags)
   if self.version>=7:header=pad(header)
   if not self.flags&128:header+=packed_info
   if self.flags&512:header=pad(header)
   return header+b''.join(chunks)+(packed_info if self.flags&128 else b'')
  result=construct(len(construct(0)));check=Bundle(result)
  if check.raw!=raw or check.nodes!=nodes:raise ValueError('bundle round-trip validation failed')
  return result
@dataclass
class Obj:
 pid:int;cls:int;off:int;size:int;typeindex:int;tablepos:int
class Asset:
 def __init__(self,b):
  self.b=b;self.version=struct.unpack_from('>I',b,8)[0]
  if self.version not in (21,22,23) or b[16]!=0:raise ValueError('unsupported serialized asset version or endian')
  self.headerlen=20 if self.version==21 else 48
  if self.version==21:self.msize,flen,_,self.dataoff=struct.unpack_from('>4I',b,0)
  else:self.msize,flen,self.dataoff,_=struct.unpack_from('>IQQQ',b,20)
  if flen!=len(b) or self.dataoff>flen:raise ValueError('bad serialized file length')
  f=io.BytesIO(b);f.seek(self.headerlen);self.engine=cstr(f);self.platform=i32(f);self.tree=read(f,'<?');self.types=[];self.trees=[];self.type_records=[]
  for _ in bounds(i32(f)):
   cls=i32(f);f.read(3)
   if cls==114:f.read(16)
   hashpos=f.tell();typehash=f.read(16);nodeslist=[];blobpos=f.tell();treeblob=None
   if self.tree:
    if self.version==23:
     f.read(16);sz=u32(f);treeblob=f.read(sz)
    else:
     nn=u32(f);ss=u32(f)
     if nn>100000 or ss>10000000:raise ValueError('oversized type tree')
     raw=f.read(nn*32);strings=f.read(ss)
     def s(x):
      if x&0x80000000:return '#'+str(x&0x7fffffff)
      return strings[x:strings.index(b'\0',x)].decode()
     for j in range(nn):
      v,l,fl,t,n,size,idx,meta,h=struct.unpack_from('<HBBIIiiiQ',raw,j*32);nodeslist.append((l,s(t),s(n),size,meta))
    treeend=f.tell();f.seek(i32(f)*4,1)
   self.types.append(cls);self.trees.append(nodeslist);self.type_records.append((hashpos,blobpos,treeend,typehash,treeblob))
  self.objects=[];self.object_count_pos=f.tell()
  for _ in bounds(i32(f)):
   align(f);pid=q64(f);pos=f.tell();off=(u32(f) if self.version==21 else q64(f))+self.dataoff;sz=u32(f);typ=i32(f)
   if off<self.dataoff or off+sz>len(b) or not 0<=typ<len(self.types):raise ValueError('bad object extent')
   self.objects.append(Obj(pid,self.types[typ],off,sz,typ,pos))
  for _ in bounds(i32(f)):
   i32(f);align(f);q64(f)
  self.ext_count_pos=f.tell();self.externals=[]
  for _ in bounds(i32(f)):
   cstr(f);f.read(16);i32(f);self.externals.append(cstr(f))
  self.extern_end=f.tell()
  if self.extern_end>self.dataoff:raise ValueError('bad external table')
  self.byid={o.pid:o for o in self.objects}
 def body(self,o):return self.b[o.off:o.off+o.size]
 def reader(self,o):return io.BytesIO(self.body(o))
 def name(self,o):return astr(self.reader(o))
 def scripts(self):return {o.pid:self.name(o) for o in self.objects if o.cls==115}
 def shaders(self):return {o.pid:self.name(o) for o in self.objects if o.cls==48}
 def mat_ptrs(self):
  for o in self.objects:
   if o.cls!=21:continue
   f=self.reader(o);nm=astr(f);pos=f.tell();fid=i32(f);pid=q64(f)
   yield o,nm,pos,(fid,pid)
 def rebuild(self,replacements,new_external=None):
  if self.version not in (21,22):raise ValueError('only version-21/22 assets are rewritten')
  meta=bytearray(self.b[:self.dataoff]);output=bytearray();last=self.dataoff
  for o in sorted(self.objects,key=lambda x:x.off):
   if o.off<last:raise ValueError('overlap in asset objects')
   output.extend(self.b[last:o.off])
   # Preserve alignment, adding padding only when variable-sized object is changed.
   if len(output)%8!=((o.off-self.dataoff)%8):output.extend(bytes(((o.off-self.dataoff)%8-len(output))%8))
   val=replacements.get(o.pid,self.body(o))
   struct.pack_into('<II' if self.version==21 else '<qI',meta,o.tablepos,len(output),len(val));output.extend(val);last=o.off+o.size
  output.extend(self.b[last:])
  if new_external is not None:
   oldend=self.headerlen+self.msize
   if oldend>self.dataoff or any(meta[oldend:]):raise ValueError('metadata padding unsupported')
   struct.pack_into('<i',meta,self.ext_count_pos,len(self.externals)+1)
   record=b'\0'*21+new_external.encode()+b'\0'
   meta=bytearray(pad(bytes(meta[:self.extern_end])+record+bytes(meta[self.extern_end:oldend])))
   newmsize=self.msize+len(record)
   if self.version==21:struct.pack_into('>4I',meta,0,newmsize,len(meta)+len(output),self.version,len(meta))
   else:struct.pack_into('>IQQ',meta,20,newmsize,len(meta)+len(output),len(meta))
  elif self.version==21:struct.pack_into('>I',meta,4,len(meta)+len(output))
  else:struct.pack_into('>Q',meta,24,len(meta)+len(output))
  result=bytes(meta)+bytes(output);a=Asset(result)
  if len(a.objects)!=len(self.objects):raise ValueError('object count changed')
  if a.externals!=self.externals+([new_external] if new_external else []):raise ValueError('external verification failed')
  for old,new in zip(self.objects,a.objects):
   if (old.pid,old.cls)!=(new.pid,new.cls) or a.body(new)!=replacements.get(old.pid,self.body(old)):raise ValueError('asset object round-trip verification failed')
  return result
