import sys, zlib, struct, os
sys.path.insert(0,'tools')
from pakparse import parse

def get(p, e, data):
    off=e['off']; size=e['size']; usz=e['usize']
    # compressed entries: block table gives absolute offsets
    return data[off:off+size]

def main(pak, pattern, outdir):
    p=parse(pak)
    data=open(pak,'rb').read()
    os.makedirs(outdir, exist_ok=True)
    n=0
    for e in p['entries']:
        if pattern not in e['name']: continue
        blob=data[e['off']:e['off']+e['size']]
        out=blob
        if e['cm']!=0:
            tries={}
            try: out=zlib.decompress(blob); tries['zlib']='ok'
            except Exception as ex: tries['zlib']=str(ex)[:40]
            if len(out)!=e['usize']:
                try:
                    import gzip
                    out=gzip.decompress(blob); tries['gzip']='ok'
                except Exception as ex: tries['gzip']=str(ex)[:40]
            if len(out)!=e['usize']:
                print('DECOMP FAIL', e['name'], e['cm'], e['size'], e['usize'], tries, blob[:16].hex())
                n+=1
                if n>3: return p
                continue
        open(os.path.join(outdir, os.path.basename(e['name'])),'wb').write(out)
        print('OK', e['name'], e['usize'], '->', len(out))
        n+=1
        if n>=3: break
    return p

if __name__=='__main__':
    p=main(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else '.json', sys.argv[3] if len(sys.argv)>3 else 'out')
