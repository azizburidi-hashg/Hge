import json,subprocess
cuts={1:(0.92,3.36),2:(0.50,10.48),3:(0.59,10.92),4:(0.49,3.76),5:(0.83,3.37),6:(0.42,4.02),7:(0.76,3.40)}
tx=json.load(open("shots/reel/src/transcript.json"))
words=[];segs=[];off=0.0;parts=[]
for i,(a,b) in cuts.items():
    fa=round(a*30);fb=round(b*30);a=fa/30;b=fb/30
    p=f"shots/reel/src/t{i}.mp4";parts.append(p)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{a:.4f}","-i",f"shots/reel/src/c{i}.mp4","-frames:v",str(fb-fa),"-t",f"{b-a:.4f}","-c:v","libx264","-crf","14","-preset","fast","-r","30","-c:a","aac","-b:a","192k","-ar","48000","-af",f"afade=t=in:d=0.04,afade=t=out:st={b-a-0.06:.3f}:d=0.06",p],check=True)
    for s in tx[str(i)]:
        segs.append({"clip":i,"s":s["s"]-a+off,"e":s["e"]-a+off,"t":s["t"].strip()})
        for w in s["w"]: words.append({"clip":i,"s":round(w[0]-a+off,3),"e":round(w[1]-a+off,3),"w":w[2].strip()})
    segs.append({"cut":round(off,3)});off+=b-a
open("shots/reel/src/list.txt","w").write("".join(f"file '{p.split('/')[-1]}'\n" for p in parts))
subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i","shots/reel/src/list.txt","-c","copy","shots/reel/src/master.mp4"],check=True)
json.dump({"dur":off,"segs":segs,"words":words},open("shots/reel/src/timing.json","w"),ensure_ascii=False,indent=1)
print("dur",off)
for w in words: print(f'{w["s"]:6.2f} {w["e"]:6.2f} {w["w"]}')
