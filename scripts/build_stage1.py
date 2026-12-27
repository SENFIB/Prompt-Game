"""Stage 1 test build: 5 dubbed police radio lines.
Replaces prefetched Wave chunks in FEEDBACKGROUPS bundles + PB continuation files,
and the 5 subtitle strings in LANGUAGE/0001.BNDL (english.lang slot).
Output tree mirrors the game install root:
  LANGUAGE/0001.BNDL
  EN_US/FEEDBACKGROUPS/{267328,267341}.BNDL
  EN_US/PB/<wave_id>.SPS
"""
import sys, os, json, struct
sys.path.insert(0, 'scripts'); sys.path.insert(0, 'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from dub_pipeline import dub_file
from bndlx import eal3

SRC='dropbox'; OUT='work/output_pkg'
LINES=[ # text_id, wave_id, bundle, wav
 (644481,962320,'267328.BNDL','work/output/fa_644481.wav'),
 (644483,922449,'267328.BNDL','work/output/fa_644483.wav'),
 (644484,818896,'267328.BNDL','work/output/fa_644484.wav'),
 (644485,818895,'267328.BNDL','work/output/fa_644485.wav'),
 (788228,921546,'267341.BNDL','work/output/fa_788228.wav'),
]
def en_duration(wid):
    import wave
    w=wave.open(f'work/wave_{wid}.wav'); d=w.getnframes()/w.getframerate(); w.close(); return d

def main():
    trans={int(k):v for k,v in json.load(open('work/output/stage1_translations.json',encoding='utf-8')).items()}
    os.makedirs(f'{OUT}/EN_US/PB',exist_ok=True)
    os.makedirs(f'{OUT}/EN_US/FEEDBACKGROUPS',exist_ok=True)
    os.makedirs(f'{OUT}/LANGUAGE',exist_ok=True)
    bundles={}
    infos=[]
    for tid,wid,bname,wav in LINES:
        if bname not in bundles: bundles[bname]=read_bundle(os.path.join(SRC,bname))
        b=bundles[bname]
        ei=[i for i,e in enumerate(b['entries']) if (e.rid&0xffffffff)==wid][0]
        old=b['entries'][ei].chunks[0]
        end=en_duration(wid)
        chunk,pb,info=dub_file(wav,old,wid,target_s=end*1.25)
        info.update(text_id=tid,wave_id=wid,bundle=bname,entry_index=ei,english_dur_s=round(end,3),persian=trans[tid])
        infos.append(info)
        write_bundle(os.path.join(SRC,bname)+'.tmp', b, {}) if False else None
        # store replacement pending in dict attached to bundle object
        b.setdefault('_rep',{})[ei]=[chunk,b['entries'][ei].chunks[1],b['entries'][ei].chunks[2],b['entries'][ei].chunks[3]]
        open(f'{OUT}/EN_US/PB/{wid}.SPS','wb').write(pb)
        print(f"text {tid} wave {wid} ({bname}#{ei}) EN {end:.2f}s -> FA {info['duration_s']}s tempo {info['fit'].get('tempo')} verify {info['verify']}")
    for bname,b in bundles.items():
        write_bundle(f'{OUT}/EN_US/FEEDBACKGROUPS/{bname}', b, b['_rep'])
    # language
    lb=read_bundle(os.path.join(SRC,'0001.BNDL'))
    lang,ents=parse_language(lb['entries'][0].chunks[0])
    for sid,t in trans.items():
        for e in ents:
            if e[0]==sid: e[1]=t
    newlang=build_language(lang,ents)
    write_bundle(f'{OUT}/LANGUAGE/0001.BNDL', lb, {0:[newlang]})
    json.dump(infos,open('work/output/stage1_infos.json','w'),ensure_ascii=False,indent=1)
    print("written to",OUT)

if __name__=='__main__': main()
