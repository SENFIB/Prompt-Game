"""Criterion Bundle-2 (bnd2 version 3, Need for Speed: Hot Pursuit 2010) reader/writer.
Layout reverse-engineered from the provided files (see docs in repo README/zip):
 header 48B: magic, version=3, flags, debug_off, entry_count, entry_off=48,
             chunk_off[4] @24, @40 preserved, @44=0
 entry 80B:  u64 id @0, u64 aux_id @8, u32 usize[4] @16 (low28=size, top4=log2 align),
             u32 csize[4] @32, u32 off[4] @48 (offset inside its chunk area),
             u32 import_off @64, u32 type @68, u32 import_count @72, u32 pad @76
 stored chunk: zlib stream when compressed (len<raw), else raw bytes.
 debug XML (ResourceStringTable) sits at debug_off to EOF (kept verbatim on rewrite).
"""
import struct, zlib

class Entry:
    pass

def _decompress(raw, usize):
    if not raw: return b''
    if len(raw)==usize: 
        # could still be raw; zlib streams are shorter than raw unless incompressible
        try:
            d=zlib.decompress(raw)
            if len(d)==usize: return d
        except Exception: pass
        return raw
    return zlib.decompress(raw)

def read_bundle(path):
    d=open(path,'rb').read()
    assert d[:4]==b'bnd2', 'not bnd2'
    version,flags,debug_off,n,eo=struct.unpack_from('<IIIII',d,4)
    assert version==3, f'version {version} (expected HP2010 v3)'
    chunk_off=struct.unpack_from('<4I',d,24)
    entries=[]
    for i in range(n):
        o=eo+i*80; e=Entry()
        e.rid,e.aux=struct.unpack_from('<QQ',d,o)
        e.usize_raw=struct.unpack_from('<4I',d,o+16); e.csize_raw=struct.unpack_from('<4I',d,o+32)
        e.off=struct.unpack_from('<4I',d,o+48)
        e.import_off,e.type,e.import_count,e.pad=struct.unpack_from('<IIII',d,o+64)
        e.usize=[x&0x0fffffff for x in e.usize_raw]; e.csize=[x&0x0fffffff for x in e.csize_raw]
        e.chunks=[]; e.stored=[]
        for k in range(4):
            if e.csize[k]==0: e.chunks.append(b''); e.stored.append(b''); continue
            raw=d[chunk_off[k]+e.off[k]:chunk_off[k]+e.off[k]+e.csize[k]]
            e.stored.append(raw); e.chunks.append(_decompress(raw,e.usize[k]))
        entries.append(e)
    return dict(data=d,flags=flags,debug_off=debug_off,chunk_off=chunk_off,entries=entries,
                debug=d[debug_off:],header40=struct.unpack_from('<I',d,40)[0])

def _align(v,a): return (v+a-1)//a*a if a>1 else v

def write_bundle(path, bundle, replace):
    """replace: {entry_index: [chunk0_bytes, ...]} new decompressed chunks (only changed entries).
    Unchanged entries keep their stored bytes verbatim."""
    entries=bundle['entries']; n=len(entries); eo=48
    chunk_off=[0]*4; areas=[bytearray() for _ in range(4)]; new_off=[]; new_usize=[]; new_csize=[]
    for k in range(4):
        pos=0
        for i,e in enumerate(entries):
            if i in replace:
                data=replace[i][k] if k<len(replace[i]) else e.chunks[k]
                comp=zlib.compress(data,9) if data else b''
                stored=comp if 0<len(comp)<len(data) else data
            else:
                data=e.chunks[k]; stored=e.stored[k]
            align=1<<(e.usize_raw[k]>>28) if e.usize[k] else 1
            pos=_align(pos,align)
            if k==0: new_off.append([0]*4); new_usize.append([0]*4); new_csize.append([0]*4)
            new_off[i][k]=pos; new_usize[i][k]=len(data); new_csize[i][k]=len(stored)
            areas[k]+=b'\0'*(pos-len(areas[k])); areas[k]+=stored; pos+=len(stored)
        chunk_off[k]=eo+n*80+sum(len(areas[j]) for j in range(k))
    # areas are laid out sequentially; recompute starts consistently:
    starts=[]; cur=eo+n*80
    for k in range(4): starts.append(cur); cur+=len(areas[k])
    debug_off=cur
    out=bytearray()
    hdr=bytearray(48)
    hdr[0:4]=b'bnd2'
    struct.pack_into('<IIIII',hdr,4,3,bundle['flags'],debug_off,n,eo)
    struct.pack_into('<4I',hdr,24,*starts)
    struct.pack_into('<I',hdr,40,bundle['header40'])
    out+=hdr
    for i,e in enumerate(entries):
        ent=bytearray(80)
        struct.pack_into('<QQ',ent,0,e.rid,e.aux)
        for k in range(4):
            struct.pack_into('<I',ent,16+4*k,(e.usize_raw[k]&0xf0000000)|new_usize[i][k])
            struct.pack_into('<I',ent,32+4*k,(e.csize_raw[k]&0xf0000000)|new_csize[i][k])
            struct.pack_into('<I',ent,48+4*k,new_off[i][k])
        struct.pack_into('<IIII',ent,64,e.import_off,e.type,e.import_count,e.pad)
        out+=ent
    for k in range(4): out+=areas[k]
    out+=bundle['debug']
    open(path,'wb').write(bytes(out))
    return len(out)

# ---- LocalisedText (type 0x201) resource in HP2010 v3 bundles ----
def parse_language(data):
    lang,count,ido,_z,eo,_z2=struct.unpack_from('<6I',data,0)
    ids=struct.unpack_from(f'<{count}I',data,ido)
    out=[]
    for i,sid in enumerate(ids):
        off,ln=struct.unpack_from('<QQ',data,eo+16*i)
        s=data[off:off+2*ln].decode('utf-16le','replace')
        out.append([sid,s[:-1] if s.endswith('\0') else s])
    return lang,out

def build_language(lang, entries):
    ents=sorted(entries,key=lambda x:x[0]); n=len(ents)
    ido=24; eo=ido+4*n; pos=eo+16*n
    table=[]; blobs=[]
    for sid,text in ents:
        s=(text+'\0').encode('utf-16le')
        table.append(struct.pack('<QQ',pos,len(s)//2)); blobs.append(s); pos+=len(s)
    out=struct.pack('<6I',lang,n,ido,0,eo,0)+struct.pack(f'<{n}I',*[x[0] for x in ents])
    out+=b''.join(table)+b''.join(blobs)
    return out + b'\0'*((-len(out))%16)  # original tables are 16-byte padded
