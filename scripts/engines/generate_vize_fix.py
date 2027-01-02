#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenerate ONLY the 31 interceptor lines with ویژه text at natural base rate."""
import asyncio, json, os, subprocess, sys, time, wave
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.abspath(os.path.join(HERE,"..",".."))
SCRIPT=os.path.join(ROOT,"scripts","dubbing","dub_script.json")
PRON=os.path.join(ROOT,"scripts","dubbing","pronunciation_dict.json")
IDS=os.path.join(ROOT,"scripts","dubbing","vize_wave_ids.json")
OUT=os.path.join(ROOT,"work","output","tests","vize_fix")
VOICE_F="fa-IR-DilaraNeural"; VOICE_M="fa-IR-FaridNeural"
EMOTION_PROSODY={"calm_conversation":("+2%","+1Hz"),"confidence_authority":("+6%","+3Hz"),"urgency_tension":("+12%","+5Hz"),"happiness_excitement":("+10%","+6Hz"),"surprise_shock":("+14%","+8Hz")}
def load_pron():
    try:
        d=json.load(open(PRON,encoding="utf-8")); return d.get("words",d) if isinstance(d,dict) else {}
    except Exception: return {}
PRON_DICT=load_pron()
def apply_pronunciation(text):
    for w in sorted(PRON_DICT,key=len,reverse=True):
        if w in text: text=text.replace(w,PRON_DICT[w])
    return text
def prep_speech(x,sr,thr=0.02,max_pause=0.18,head=0.07,tail=0.15):
    fr=int(sr*0.01); n=len(x)//fr
    if n==0: return x
    rms=np.array([np.sqrt(np.mean((x[i*fr:(i+1)*fr].astype(np.float64)/32768.0)**2)) for i in range(n)])
    voiced=rms>thr; idx=np.where(voiced)[0]
    if len(idx)==0: return x
    first,last=idx[0],idx[-1]; segs=[]; s=first
    for i in range(first+1,last+2):
        if i>last or not voiced[i]: segs.append((s*fr,min(len(x),i*fr))); s=i
    fade=min(int(sr*0.003),256); out=[np.zeros(int(sr*head),dtype=np.int16)]; prev_end=None
    for a,b in segs:
        if prev_end is not None: out.append(np.zeros(min(a-prev_end,int(sr*max_pause)),dtype=np.int16))
        seg=x[a:b].astype(np.float64)
        if fade>0 and len(seg)>2*fade:
            seg[:fade]*=np.linspace(0,1,fade); seg[-fade:]*=np.linspace(1,0,fade)
        out.append(np.clip(np.rint(seg),-32768,32767).astype(np.int16)); prev_end=b
    out.append(np.zeros(int(sr*tail),dtype=np.int16))
    return np.concatenate(out)
def decode_and_prep(mp3_path,wav_path):
    import imageio_ffmpeg
    ff=imageio_ffmpeg.get_ffmpeg_exe(); raw_wav=wav_path+".raw.wav"
    subprocess.run([ff,"-y","-v","error","-i",mp3_path,"-ar","24000","-ac","1","-c:a","pcm_s16le",raw_wav],check=True)
    w=wave.open(raw_wav,"rb"); sr=w.getframerate(); x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").copy(); w.close()
    y=prep_speech(x,sr)
    w=wave.open(wav_path,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.astype("<i2").tobytes()); w.close()
    os.remove(raw_wav); return len(y)/sr
async def synth_one(sem,line,tmp,results):
    import edge_tts
    wid=str(line["wave_id"]); gender=line.get("gender","F"); voice=VOICE_M if gender=="M" else VOICE_F
    rate,pitch=EMOTION_PROSODY.get(line.get("emotion",""),("+2%","+1Hz"))
    text=apply_pronunciation(line.get("fa",""))
    out=os.path.join(OUT,wid+".wav")
    entry={"wave_id":wid,"gender":gender,"emotion":line.get("emotion"),"voice":voice,"rate":rate,"pitch":pitch}
    async with sem:
        mp3=os.path.join(tmp,wid+".mp3"); last_err=None
        for attempt in range(3):
            try:
                await edge_tts.Communicate(text,voice,rate=rate,pitch=pitch).save(mp3)
                dur=await asyncio.to_thread(decode_and_prep,mp3,out)
                entry["valid"]=os.path.exists(out) and os.path.getsize(out)>4000; entry["duration_s"]=round(dur,2); last_err=None; break
            except Exception as e:
                last_err=e; await asyncio.sleep(2*(attempt+1))
        if last_err is not None: entry["valid"]=False; entry["error"]=repr(last_err)[:300]
        results.append(entry)
async def main_async():
    lines=json.load(open(SCRIPT,encoding="utf-8"))
    if isinstance(lines,dict): lines=lines.get("lines",[])
    ids=set(json.load(open(IDS,encoding="utf-8")))
    lines=[ln for ln in lines if str(ln["wave_id"]) in ids]
    os.makedirs(OUT,exist_ok=True); tmp=os.path.join(OUT,"_tmp_mp3"); os.makedirs(tmp,exist_ok=True)
    sem=asyncio.Semaphore(4); results=[]; t0=time.time()
    tasks=[synth_one(sem,ln,tmp,results) for ln in lines]
    for coro in asyncio.as_completed(tasks): await coro
    ok=sum(1 for r in results if r.get("valid"))
    json.dump({"lines":results,"total":len(lines)},open(os.path.join(OUT,"manifest.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    print(f"DONE valid={ok}/{len(lines)} in {round(time.time()-t0)}s",flush=True)
if __name__=="__main__": asyncio.run(main_async())
