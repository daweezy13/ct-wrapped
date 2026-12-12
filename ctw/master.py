import numpy as np,wave,sys,subprocess,re
SR=48000
def rd(p):
    w=wave.open(p);x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).T/32768.0;return x
def lp(x,hi):
    X=np.fft.rfft(x,axis=1);f=np.fft.rfftfreq(x.shape[1],1/SR);return np.fft.irfft(X/np.sqrt(1+(f/hi)**8),x.shape[1],axis=1)
def up4(x):
    n=x.shape[1];X=np.fft.rfft(x,axis=1);Y=np.zeros((2,2*n+1),complex);Y[:,:X.shape[1]]=X;return np.fft.irfft(Y,4*n,axis=1)*4
def limit(x,ceil_db):
    c=10**(ceil_db/20)
    for it in range(3):
        pk=np.abs(up4(x)).max(0).reshape(-1,4).max(1)   # true-peak per sample
        g=np.minimum(1,c/np.maximum(pk,1e-9))
        # lookahead 1.5ms min filter + 60ms release smoothing
        la=int(0.0015*SR);
        gm=np.array([g[max(0,i-la):i+la+1].min() for i in range(0,len(g))]) if False else None
        from numpy.lib.stride_tricks import sliding_window_view as sw
        gp=np.pad(g,(la,la),constant_values=1);gm=sw(gp,2*la+1).min(1)
        a=np.exp(-1/(0.06*SR));out=np.empty_like(gm);v=1.0
        # attack instant (gm already looks ahead), release exponential
        for i in range(len(gm)):
            v=gm[i] if gm[i]<v else a*v+(1-a)*gm[i]; out[i]=v
        x=x*out
    return x
x=rd(sys.argv[1]);gain=float(sys.argv[3]);ceil=float(sys.argv[4])
x=lp(x,float(sys.argv[5]) if len(sys.argv)>5 else 15500)*10**(gain/20); x=limit(x,ceil)

w=wave.open(sys.argv[2],'wb');w.setnchannels(2);w.setsampwidth(3);w.setframerate(SR)
y=(np.clip(x.T,-1,1)*8388607).astype('<i4');b=y.astype('<i4').tobytes();bb=bytearray()
a=np.frombuffer(b,np.uint8).reshape(-1,4)[:,:3];w.writeframes(a.tobytes());w.close()
