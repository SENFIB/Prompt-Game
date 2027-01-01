import struct, sys, os

class R:
    def __init__(s, d, p=0): s.d=d; s.p=p
    def u8(s):
        v=s.d[s.p]; s.p+=1; return v
    def i32(s):
        v=struct.unpack_from('<i',s.d,s.p)[0]; s.p+=4; return v
    def u32(s):
        v=struct.unpack_from('<I',s.d,s.p)[0]; s.p+=4; return v
    def i64(s):
        v=struct.unpack_from('<q',s.d,s.p)[0]; s.p+=8; return v
    def raw(s,n):
        v=s.d[s.p:s.p+n]; s.p+=n; return v
    def fstr(s):
        n=s.i32()
        if n==0: return ''
        if n<0:
            n=-n
            b=s.raw(n*2)
            return b[:-2].decode('utf-16-le', 'replace')
        else:
            b=s.raw(n)
            return b[:-1].decode('latin-1', 'replace')

FOOTER_MAGIC=0x5A6F12E1

def parse(path):
    d=open(path,'rb').read()
    m=b'\xe1\x12\x6f\x5a'
    idx=d.rfind(m)
    if idx<0: raise Exception('no footer')
    r=R(d, idx+4)
    version=r.i32(); index_off=r.i64(); index_size=r.i64()
    hash=r.raw(20)
    if version >= 7:
        keyguid=r.raw(16)
    if version >= 8:
        # compression method names, 5 x 32 bytes
        names=[]
        for i in range(4):
            nm=r.raw(32).split(b'\0')[0].decode('latin-1')
            names.append(nm)
    else:
        names=['NONE']
    r2=R(d, index_off)
    mount=r2.fstr()
    n=r2.i32()
    entries=[]
    for i in range(n):
        fn=r2.fstr()
        off=r2.i64(); size=r2.i64(); usize=r2.i64()
        if version >= 8:
            cmi=r.i32()
        else:
            cmi=r2.i32()
        h=r2.raw(20)
        flags=0
        if version >= 3:
            if cmi != 0:
                cnt=r2.i32()
                blocks=[]
                for _ in range(cnt):
                    bs=r2.i64(); be=r2.i64(); blocks.append((bs,be))
            flags=r2.u8()
            bsize=r2.u32()
        else:
            flags=0
        entries.append(dict(name=fn, off=off, size=size, usize=usize, cm=cmi, flags=flags, enc=bool(flags&1)))
    return dict(path=path, version=version, mount=mount, entries=entries, names=names)

if __name__=='__main__':
    p=parse(sys.argv[1])
    print('version',p['version'],'mount',p['mount'],'n',len(p['entries']))
    enc=sum(1 for e in p['entries'] if e['enc'])
    comp=sum(1 for e in p['entries'] if e['cm']!=0)
    print('encrypted entries',enc,'compressed',comp)
    for e in p['entries'][:20]:
        print(e['cm'], e['enc'], e['usize'], e['name'])
