"""Extract from the provided Dropbox 'Game Mod' files:
 english_strings.csv  - all 9303 LocalisedText strings of LANGUAGE/0001.BNDL (english.lang)
 feedback_mapping.csv - speech messages found in EN_US/FEEDBACKGROUPS/*.BNDL:
                        GeneSysInstance -> text id (@160 in the reference instances)
                        + the 7 wave ids stored right after it (first = English EN_US/PB wave).
 Usage: python3 scripts/extract_game_data.py <dropbox_dir> <out_dir>
"""
import sys, os, csv, json, glob, struct
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from bndl3 import read_bundle, parse_language

def main(src, out):
    os.makedirs(out, exist_ok=True)
    b=read_bundle(os.path.join(src,'0001.BNDL'))
    lang,ents=parse_language(b['entries'][0].chunks[0])
    textmap={sid:t for sid,t in ents}
    with open(os.path.join(out,'english_strings.csv'),'w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerow(['id_hex','id_dec','english'])
        for sid,t in ents: w.writerow([f'0x{sid:08X}',sid,t])
    # wave index
    bundles=sorted(glob.glob(os.path.join(src,'*.BNDL')))
    wave_index={}; parsed={}
    for p in bundles:
        try: bb=read_bundle(p)
        except Exception: continue
        parsed[os.path.basename(p)]=bb
        for e in bb['entries']:
            if e.type==0x81: wave_index[e.rid&0xffffffff]=(os.path.basename(p), e.usize[0])
    json.dump({str(k):v for k,v in wave_index.items()}, open(os.path.join(out,'wave_index.json'),'w'), indent=1)
    rows=[]
    for name,bb in parsed.items():
        for e in bb['entries']:
            if e.type!=0x13: continue
            c=e.chunks[0]
            if not c: continue
            hits=[]
            for off in range(0,len(c)-3,4):
                v,=struct.unpack_from('<I',c,off)
                if v in textmap: hits.append((off,v))
            for off,tid in hits:
                run=[]
                for o2 in range(off+100, min(len(c)-3,off+260),4):
                    v,=struct.unpack_from('<I',c,o2)
                    if 200000<=v<=1400000: run.append(v)
                if len(run)>=5:
                    wid=run[0]
                    rows.append(dict(bundle=name, instance_id=e.rid&0xffffffff, text_id=tid,
                                     english=textmap[tid], wave_id_en=wid,
                                     wave_bundle=wave_index.get(wid,['',''])[0],
                                     wave_prefetch_bytes=wave_index.get(wid,['',0])[1],
                                     other_lang_wave_ids=run[1:7]))
                    break
    with open(os.path.join(out,'feedback_mapping.csv'),'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['bundle','instance_id','text_id','english','wave_id_en','wave_bundle','wave_prefetch_bytes','other_lang_wave_ids'])
        w.writeheader()
        for r in rows: w.writerow(r)
    json.dump(rows, open(os.path.join(out,'feedback_mapping.json'),'w',encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"english strings: {len(ents)} | feedback messages mapped: {len(rows)} | waves indexed: {len(wave_index)}")

if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'dropbox', sys.argv[2] if len(sys.argv)>2 else 'work/output')
