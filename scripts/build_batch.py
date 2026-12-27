"""Cumulative dub build: every line in work/output/lines_registry.json
(text_id, wave_id, bundle, wav, en_dur_s) -> output_pkg tree mirroring the game root.
Usage: python3 scripts/build_batch.py  (uses work/venv/bin/python)
"""
import sys, os, json, shutil, wave
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from dub_pipeline import dub_file

SRC='dropbox'; OUT='work/output_pkg'
def main():
    lines=json.load(open('work/output/lines_registry.json',encoding='utf-8'))
    trans={int(k):v for k,v in json.load(open('work/output/translations_all.json',encoding='utf-8')).items()}
    shutil.rmtree(OUT,ignore_errors=True)
    os.makedirs(f'{OUT}/EN_US/PB'); os.makedirs(f'{OUT}/EN_US/FEEDBACKGROUPS'); os.makedirs(f'{OUT}/LANGUAGE')
    bundles={}; infos=[]
    for ln in lines:
        tid,wid,bn=ln['text_id'],ln['wave_id'],ln['bundle']
        if bn not in bundles: bundles[bn]=read_bundle(os.path.join(SRC,bn))
        b=bundles[bn]
        ei=[i for i,e in enumerate(b['entries']) if (e.rid&0xffffffff)==wid][0]
        old=b['entries'][ei].chunks[0]
        chunk,pb,info=dub_file(ln['wav'],old,wid,target_s=ln['en_dur']*1.25)
        info.update(text_id=tid,wave_id=wid,bundle=bn,entry_index=ei,english_dur_s=ln['en_dur'],persian=trans[tid])
        infos.append(info)
        b.setdefault('_rep',{})[ei]=[chunk]+list(b['entries'][ei].chunks[1:])
        open(f'{OUT}/EN_US/PB/{wid}.SPS','wb').write(pb)
        print(f"text {tid} wave {wid} ({bn}#{ei}) EN {ln['en_dur']:.2f}s -> FA {info['duration_s']}s tempo {info['fit'].get('tempo')} ok={info['verify']['ok']}")
    for bn,b in bundles.items():
        write_bundle(f'{OUT}/EN_US/FEEDBACKGROUPS/{bn}',b,b['_rep'])
    lb=read_bundle(os.path.join(SRC,'0001.BNDL'))
    lang,ents=parse_language(lb['entries'][0].chunks[0])
    tmap={e[0]:e for e in ents}
    for sid,t in trans.items(): tmap[sid][1]=t
    write_bundle(f'{OUT}/LANGUAGE/0001.BNDL',lb,{0:[build_language(lang,ents)]})
    json.dump(infos,open('work/output/all_infos.json','w'),ensure_ascii=False,indent=1)
    print(f"built {len(lines)} lines -> {OUT}")
if __name__=='__main__': main()
