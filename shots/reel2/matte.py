import subprocess,numpy as np,onnxruntime as ort,sys,time
W,H=1080,1920
M=sys.argv[1]
so=ort.SessionOptions();so.intra_op_num_threads=4
s=ort.InferenceSession(M,so,providers=["CPUExecutionProvider"])
src=subprocess.Popen(["ffmpeg","-v","error","-i","shots/reel2/src/master.mp4","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
dst=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","gray","-s",f"{W}x{H}","-r","30","-i","-","-c:v","ffv1","shots/reel2/src/alpha.mkv"],stdin=subprocess.PIPE)
rec=[np.zeros([1,1,1,1],np.float32)]*4;dsr=np.array([0.25],np.float32)
n=0;t0=time.time()
while True:
    b=src.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    x=np.frombuffer(b,np.uint8).reshape(H,W,3).transpose(2,0,1)[None].astype(np.float32)/255
    fgr,pha,*rec=s.run([],{"src":x,"r1i":rec[0],"r2i":rec[1],"r3i":rec[2],"r4i":rec[3],"downsample_ratio":dsr})
    dst.stdin.write((pha[0,0]*255).clip(0,255).astype(np.uint8).tobytes());n+=1
    if n%60==0: print(n,round(time.time()-t0,1),flush=True)
dst.stdin.close();dst.wait();print("done",n,time.time()-t0)
