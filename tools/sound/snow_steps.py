"""Snow steps of 1.1 -> mono, each at the A-weighted energy of the sand and grass steps.

1.1's were 9 dB louder than those, one of the four as quiet as them, and stereo, unlike all other steps.
Run it in a folder with sg_pak0.pk3's sound/footsteps/*.wav; it writes new/snow1..4.wav, which go to
pkg/smokinguns/sgpx_src.dpkdir/sound/footsteps."""
import glob, os, wave
import numpy as np
os.makedirs('new', exist_ok=True)
def rd(p):
    w=wave.open(p); assert w.getsampwidth()==2; x=np.frombuffer(w.readframes(w.getnframes()),"<i2").reshape(-1,w.getnchannels())/32768.; return x,w.getframerate()
def en(x,r):
    n=1<<17; F=np.fft.rfft(x,n); f=np.fft.rfftfreq(n,1/r)+1e-9
    A=12194**2*f**4/((f**2+20.6**2)*np.sqrt((f**2+107.7**2)*(f**2+737.9**2))*(f**2+12194**2))*10**(2/20)
    y=np.fft.irfft(F*A)[:len(x)]; return 10*np.log10((y**2).sum()/r)
ref=np.mean([en(rd(p)[0].mean(1),rd(p)[1]) for p in glob.glob("sand?.wav")+glob.glob("grass?.wav")]); print("sand+grass",round(ref,1))
for i in range(1,5):
    s,r=rd(f"snow{i}.wav"); m=s.mean(1); e=en(m,r); g=10**((ref-e)/20); y=m*g
    print(i,"L/R corr",round(np.corrcoef(s.T)[0,1],2),"mono",round(e,1),"gain",round(20*np.log10(g),1),"peak",round(20*np.log10(abs(y).max()),1))
    w=wave.open(f"new/snow{i}.wav","wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(r); w.writeframes((np.clip(y,-1,1)*32767).round().astype("<i2").tobytes()); w.close()
