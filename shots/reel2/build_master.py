import json,subprocess
cuts=[(1,0.0,5.6),(2,0.68,5.1),(3,0.70,7.30),(4,0.64,7.72),(5,0.68,4.55),(6,0.93,6.05),(7,0.60,2.58),(8,0.84,4.85),(8,6.10,10.15),(9,0.52,13.2)]
tx=json.load(open("shots/reel2/src/transcript.json"))
words=[];segs=[];off=0.0;parts=[]
for n,(i,a,b) in enumerate(cuts):
    fa=round(a*30);fb=round(b*30);a=fa/30;b=fb/30
    p=f"shots/reel2/src/s{n}.mp4";parts.append(p)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{a:.4f}","-i",f"shots/reel2/src/c{i}.mp4","-frames:v",str(fb-fa),"-t",f"{b-a:.4f}","-c:v","libx264","-crf","14","-preset","fast","-r","30","-c:a","aac","-b:a","192k","-ar","48000","-af",f"afade=t=in:d=0.04,afade=t=out:st={b-a-0.06:.3f}:d=0.06",p],check=True)
    for s in tx[str(i)]:
        if s["e"]<a or s["s"]>b: continue
        segs.append({"clip":i,"s":s["s"]-a+off,"e":s["e"]-a+off,"t":s["t"].strip()})
        for w in s["w"]:
            if w[1]>a+0.05 and w[0]<b-0.05: words.append({"clip":i,"s":round(w[0]-a+off,3),"e":round(w[1]-a+off,3),"w":w[2].strip()})
    segs.append({"cut":round(off,3)});off+=b-a
open("shots/reel2/src/list.txt","w").write("".join(f"file '{p.split('/')[-1]}'\n" for p in parts))
subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i","shots/reel2/src/list.txt","-c","copy","shots/reel2/src/master.mp4"],check=True)
json.dump({"dur":off,"segs":segs,"words":words},open("shots/reel2/src/timing.json","w"),ensure_ascii=False,indent=1)
print("dur",off)
for w in words: print(f'{w["s"]:6.2f} {w["e"]:6.2f} {w["w"]}')
