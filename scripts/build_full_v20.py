"""Full dialogue dub build.
For every mapped feedback wave (224): encode Persian audio to EALayer3 SPS and
place it according to the original Wave kind found in the bundles:
 type2 (prefetched): bundle holds header + first SPS blocks, remainder in EN_US/PB/<id>.SPS
 type3 (in-bundle) : bundle holds the complete SPS stream
 type1 (stream ref): standalone EN_US/<id>.SPS file (bundle header duration updated)
Also replaces all 221 dialogue subtitle strings in LANGUAGE/0001.BNDL.
Sources: HQ recordings (fa_<text>.wav) for 25 texts, espeak (espeak/fa_<text>.wav) for the rest.
"""
import sys, os, json, shutil, struct
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from dub_pipeline import load_wav, prep_speech_v2, wsola, encode_prepped, verify_roundtrip, split_prefetch
import numpy as np
def fit2(x16, sr, en_s):
    y = prep_speech_v2(x16, sr)
    dur = len(y) / sr
    info = dict(prepped_s=round(dur, 3), tempo=1.0)
    if en_s:
        tmax = en_s * 1.15; tmin = en_s * 0.95
        tempo = 1.0
        if dur > tmax: tempo = min(1.6, dur / tmax)
        elif dur < tmin: tempo = max(0.85, dur / tmin)
        if abs(tempo - 1.0) > 0.02:
            yf = wsola(y.astype(np.float64), tempo)
            cand = np.clip(np.rint(yf), -32768, 32767).astype(np.int16)
            rms = lambda a: float(np.sqrt(np.mean((a.astype(np.float64)/32768.0)**2))) if len(a) else 0.0
            if len(cand) and rms(cand) > 0.4 * rms(y):
                y = cand
            else:
                info['tempo_fallback'] = 'wsola rejected (silent), kept pace'
            info['tempo'] = round(float(tempo), 3)
            info['fitted_s'] = round(len(y) / sr, 3)
    return y, info


def radio_effect(y, sr, seed):
    """Pursuit-radio flavour matching the original: band-limited voice + static bed + sparse crackle."""
    from scipy.signal import butter, sosfilt
    x = np.asarray(y, dtype=np.float32) / 32768.0
    sos = butter(2, [400, 3000], btype='bandpass', fs=sr, output='sos')
    v = sosfilt(sos, x).astype(np.float32)
    out = (0.9 * v + 0.1 * x).astype(np.float32)
    rng = np.random.default_rng(int(seed))
    vrms = float(np.sqrt(np.mean(v ** 2))) or 0.1
    noise = rng.standard_normal(len(x)).astype(np.float32)
    sosn = butter(2, [900, 4500], btype='bandpass', fs=sr, output='sos')
    noise = sosfilt(sosn, noise).astype(np.float32)
    nrms = float(np.sqrt(np.mean(noise ** 2))) or 1.0
    noise *= (0.12 * vrms / nrms)
    out = out + noise
    idx = rng.random(len(x)) < 0.0006
    if idx.any():
        out[idx] += rng.standard_normal(int(idx.sum())).astype(np.float32) * (0.30 * vrms)
    # squelch bursts framing the transmission; static bed above runs continuously under speech
    def _burst(n, lvl, decay=False):
        b = rng.standard_normal(n).astype(np.float32)
        b = sosfilt(sosn, b).astype(np.float32)
        br = float(np.sqrt(np.mean(b ** 2))) or 1.0
        b *= (lvl * vrms / br)
        if decay: b *= np.linspace(1.0, 0.3, n).astype(np.float32)
        return b
    out = np.concatenate([_burst(int(0.12*sr), 0.20), out, _burst(int(0.18*sr), 0.16, True)])
    out = np.clip(out, -1.0, 1.0)
    return np.clip(np.rint(out * 32767), -32768, 32767).astype(np.int16)

HF_TIDS = set()
for _b in ('HF1', 'HF2'):
    HF_TIDS.update(int(t) for t in json.load(open(f'work/hq7/manifest_{_b}.json', encoding='utf-8'))['tids'])


URGENT_TIDS = {644483,644491,644509,644513,644518,644521,644531,644536,644539,644543,644544,644561,644563,
732992,752003,752008,752018,752023,752028,752038,752048,752063,752078,752083,752088,752098,752111,752118,
788228,788229,788234,788236}
SRC='dropbox'; OUT='work/output_pkg_v20'
HQ_TEXTS={644481,644483,644484,644485,788228,644486,644487,644488,644489,644490,644491,644492,
644547,644548,644549,473035,473928,473939,527103,644497,644499,644500,644505,644507,644508}

def build_chunk(old, wid, sps, samples, mode):
    hdr=bytearray(old[:128]); hdr+=b'\0'*max(0,128-len(hdr))
    if mode=='prefetch': stream,_=split_prefetch(sps,5)
    else: stream=sps
    path_off=(128+len(stream)+3)&~3
    struct.pack_into('<I',hdr,0x00,128)
    struct.pack_into('<I',hdr,0x10,path_off)
    struct.pack_into('<f',hdr,0x20,1.0)
    struct.pack_into('<f',hdr,0x24,samples*1000.0/48000.0)
    struct.pack_into('<I',hdr,0x28,len(stream))
    struct.pack_into('<I',hdr,0x30,3 if mode=='full' else 2)
    struct.pack_into('<I',hdr,0x34,1)
    chunk=bytes(hdr)+stream
    chunk+=b'\0'*(path_off-len(chunk))
    chunk+=f"EN_US\\PB\\{wid}.SPS\0".encode()
    chunk+=b'\0'*((-len(chunk))%16)
    rest=sps[len(stream):] if mode=='prefetch' else b''
    return chunk,rest

def main():
    info=json.load(open('work/output/wave_info.json',encoding='utf-8'))
    trans={int(k):v for k,v in json.load(open('work/output/shaped_v19.json',encoding='utf-8')).items()}
    for sub in ('EN_US','LANGUAGE'):
        shutil.rmtree(f'{OUT}/{sub}',ignore_errors=True)
    os.makedirs(f'{OUT}/EN_US/PB'); os.makedirs(f'{OUT}/EN_US/FEEDBACKGROUPS'); os.makedirs(f'{OUT}/LANGUAGE')
    bundles={}; reps={}; infos=[]; pb_count=0; standalone=[]; sps_store={}
    def get_bundle(bn):
        if bn not in bundles: bundles[bn]=read_bundle(os.path.join(SRC,bn))
        return bundles[bn]
    for wid_s,v in sorted(info.items(),key=lambda kv:int(kv[0])):
        wid=int(wid_s); tid=v['text_id']; en_dur=v['en_dur']
        srcwav=f'work/output/hq7/fa_{tid}.wav'
        x,sr=load_wav(srcwav)
        prepped,fit=fit2(x,sr,en_dur*2.2)
        _med=226 if v.get('gender')=='F' else 154
        _ratio=(v.get('f0') or _med)/_med
        _pf=1+(_ratio-1)*0.5
        _pf=max(0.98,min(1.10 if tid in URGENT_TIDS else 1.04,_pf))
        if abs(_pf-1.0)>0.002:
            _n=len(prepped); _m=max(1,int(_n/_pf))
            prepped=np.interp(np.linspace(0,_n-1,_m),np.arange(_n),prepped.astype(np.float64)).astype(np.int16)
        prepped = radio_effect(prepped, sr, tid)  # all Central/dispatch dialogue is radio in the original
        sps,head,a48=encode_prepped(prepped,sr)
        sps_store[wid]=(sps,head['samples'])
        ver=verify_roundtrip(sps,a48)
        kinds={f['type'] for f in v['places']}
        rec=dict(text_id=tid,wave_id=wid,english_dur_s=en_dur,fa_duration_s=round(head['samples']/48000,3),
                 tempo=fit.get('tempo',1.0),source='hq7',verify_ok=ver['ok'],kinds=sorted(kinds),places=len(v['places']))
        infos.append(rec)
        if not ver['ok']: print("VERIFY FAIL",wid,tid,ver)
        for f in v['places']:
            bn=f['bundle']; b=get_bundle(bn); ei=f['entry']; e=b['entries'][ei]; old=e.chunks[0]
            reps.setdefault(bn,{})
            if f['type']==2:
                chunk,rest=build_chunk(old,wid,sps,head['samples'],'prefetch')
                reps[bn][ei]=[chunk]+list(e.chunks[1:])
                open(f'{OUT}/EN_US/PB/{wid}.SPS','wb').write(rest); pb_count+=1
            elif f['type']==3:
                chunk,_=build_chunk(old,wid,sps,head['samples'],'full')
                reps[bn][ei]=[chunk]+list(e.chunks[1:])
            elif f['type']==1:
                hdr=bytearray(old); struct.pack_into('<f',hdr,0x24,head['samples']*1000.0/48000.0)
                reps[bn][ei]=[bytes(hdr)]+list(e.chunks[1:])
                rel=old[0x10] if len(old)>0x13 else 0x38
                path=old[rel:].split(b'\0')[0].decode()
                outrel=path.replace('\\','/')
                assert not outrel.upper().startswith('EN_US/PB'), (wid,path)
                os.makedirs(os.path.dirname(f'{OUT}/'+outrel),exist_ok=True)
                open(f'{OUT}/'+outrel,'wb').write(sps)
                standalone.append(outrel)
            else:
                print("UNKNOWN TYPE",wid,f)
        if int(wid_s)%50==0: print("progress wave",wid)

    # --- SPEECHEVENTS / ROADSPEECH duplicates of dubbed waves (same recording, bank copy) ---
    import re as _re
    _known={}
    for _ws,_v in info.items(): _known.setdefault(_v['en_dur']*1000,[]).append((int(_ws),_v['text_id']))
    def _bank_matches(bn,tol):
        b=get_bundle(bn); refs={}
        for ei,e in enumerate(b['entries']):
            mm=_re.search(rb'(\d+)\.SPS', e.chunks[0])
            if mm: refs[int(mm.group(1))]=(ei, struct.unpack_from('<f', e.chunks[0], 0x24)[0])
        res={}
        for wid,(ei,dur) in refs.items():
            if str(wid) in info: continue
            cand={}
            for k,ws in _known.items():
                if abs(k-dur)<=tol:
                    for w,t in ws: cand[w]=t
            if len(cand)==1: res[wid]=(ei,list(cand.keys())[0])
        return res,b
    _mse,_bse=_bank_matches('SPEECHEVENTS.BNDL',0.6)
    _mrs,_brs=_bank_matches('ROADSPEECH.BNDL',0.6)
    _mse15,_=_bank_matches('SPEECHEVENTS.BNDL',1.5)
    _mrs15,_=_bank_matches('ROADSPEECH.BNDL',1.5)
    _se_src={v[1] for v in _mse15.values()}; _rs_src={v[1] for v in _mrs15.values()}
    for _wid,_v in _mse15.items():
        if _wid not in _mse and _v[1] in _rs_src: _mse[_wid]=_v
    for _wid,_v in _mrs15.items():
        if _wid not in _mrs and _v[1] in _se_src: _mrs[_wid]=_v
    for _bn,_mp,_b in (('SPEECHEVENTS.BNDL',_mse,_bse),('ROADSPEECH.BNDL',_mrs,_brs)):
        for _wid,(_ei,_swid) in _mp.items():
            _sps,_samples=sps_store[_swid]
            _e=_b['entries'][_ei]; _hdr=bytearray(_e.chunks[0])
            struct.pack_into('<f',_hdr,0x24,_samples*1000.0/48000.0)
            reps.setdefault(_bn,{})[_ei]=[bytes(_hdr)]+list(_e.chunks[1:])
            open(f'{OUT}/EN_US/{_wid}.SPS','wb').write(_sps)
        print(f'{_bn}: duplicate-bank waves replaced={len(_mp)}')
    for bn,b in bundles.items():
        dest = bn if bn in ('ROADSPEECH.BNDL','SPEECHEVENTS.BNDL') else bn
        sub = 'EN_US' if bn in ('ROADSPEECH.BNDL','SPEECHEVENTS.BNDL') else 'EN_US/FEEDBACKGROUPS'
        write_bundle(f'{OUT}/{sub}/{bn}',b,reps.get(bn,{}))
    lb=get_bundle('0001.BNDL')
    lang,ents=parse_language(lb['entries'][0].chunks[0])
    tmap={e[0]:e for e in ents}
    for sid,t in trans.items(): tmap[sid][1]=t
    write_bundle(f'{OUT}/LANGUAGE/0001.BNDL',lb,{0:[build_language(lang,ents)]})
    json.dump(infos,open('work/output/full_infos_v20.json','w'),ensure_ascii=False,indent=1)
    print(f"waves={len(infos)} pb_writes={pb_count} standalone={len(set(standalone))} bundles={len(bundles)}")
    print("verify fails:",[i['wave_id'] for i in infos if not i['verify_ok']])
if __name__=='__main__': main()
